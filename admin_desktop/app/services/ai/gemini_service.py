"""Hybrid AI Engine: Groq LLM (Dual-Key Failover) -> Google Gemini -> ₹0 Offline Mock Fallback."""

from __future__ import annotations

import json
import math
import re
import urllib.request
from pathlib import Path
from typing import Any

from app.config import AppSettings
from app.db.repositories.analytics_repo import AnalyticsRepository
from app.db.repositories.complaint_repo import ComplaintRepository
from app.db.supabase_client import SupabaseGateway
from app.services.ai.base import (
    AIService,
    ComplaintTriageResult,
    CopilotResponse,
    DuplicateCheckResult,
    DuplicateMatch,
    MonthlyBriefResult,
    NoticeDraftResult,
)
from app.services.ai.mock_ai_service import MockAIService
from app.services.ai.prompts import MONTHLY_BRIEF_PROMPT, NOTICE_DRAFTER_PROMPT, TRIAGE_SYSTEM_PROMPT


GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"


def _extract_json_block(raw: str) -> str:
    txt = raw.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", txt, flags=re.IGNORECASE)
    if m:
        return m.group(1).strip()
    start = txt.find("{")
    end = txt.rfind("}")
    if start != -1 and end > start:
        return txt[start : end + 1]
    return txt


class GeminiAIService(AIService):
    """Uses Groq OpenAI-compatible LLM (Key1 + Key2 failover) or Gemini, with offline Mock fallback."""

    def __init__(
        self,
        settings: AppSettings,
        complaint_repo: ComplaintRepository,
        analytics_repo: AnalyticsRepository,
        cloud: SupabaseGateway,
    ) -> None:
        self.settings = settings
        self.complaint_repo = complaint_repo
        self.analytics_repo = analytics_repo
        self.cloud = cloud
        self.fallback = MockAIService(complaint_repo, analytics_repo)
        self._client: Any = None
        if settings.has_gemini:
            try:
                from google import genai

                self._client = genai.Client(api_key=settings.gemini_api_key)
            except Exception:
                self._client = None

    @property
    def provider_name(self) -> str:
        if self.settings.has_groq:
            return f"Groq ({self.settings.groq_model}) ⚡"
        if self._client:
            return f"Gemini ({self.settings.gemini_model})"
        return self.fallback.provider_name

    # ------------------------------------------------------------------
    # Groq Chat Completions (Key 1 -> Key 2 automatic failover)
    # ------------------------------------------------------------------
    def _groq_keys(self) -> list[str]:
        keys: list[str] = []
        for k in (self.settings.groq_api_key, self.settings.groq_backup_api_key):
            clean = str(k or "").strip()
            if clean and clean not in keys:
                keys.append(clean)
        return keys

    def _call_groq(
        self,
        messages: list[dict[str, str]],
        max_tokens: int = 1000,
        json_mode: bool = False,
    ) -> str | None:
        keys = self._groq_keys()
        if not keys:
            return None

        models = [self.settings.groq_model or "openai/gpt-oss-120b"]
        if models[0] != "openai/gpt-oss-20b":
            models.append("openai/gpt-oss-20b")

        for key in keys:
            for model_id in models:
                payload: dict[str, Any] = {
                    "model": model_id,
                    "messages": messages,
                    "max_completion_tokens": max_tokens,
                    "temperature": 0.25,
                }
                if "gpt-oss" in model_id:
                    payload["reasoning_effort"] = "low"
                if json_mode:
                    payload["response_format"] = {"type": "json_object"}
                req = urllib.request.Request(
                    GROQ_CHAT_URL,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {key}",
                        "User-Agent": "MaziGrampanchayat/2.0",
                    },
                )
                try:
                    with urllib.request.urlopen(req, timeout=22) as resp:
                        body = json.loads(resp.read().decode("utf-8"))
                    content = (
                        body.get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "")
                        .strip()
                    )
                    if content:
                        return content
                except Exception:
                    continue
        return None

    def _live_admin_context(self) -> dict[str, Any]:
        snap = self.analytics_repo.dashboard_snapshot()
        db = self.analytics_repo.db
        pending_certs = db.query_all(
            "SELECT application_no, applicant_name, certificate_type, ward, status FROM certificate_applications ORDER BY applied_at DESC LIMIT 8"
        )
        sign_reqs = db.query_all(
            "SELECT request_no, citizen_name, document_title, signatory_role, status FROM document_sign_requests ORDER BY created_at DESC LIMIT 6"
        )
        emg = db.query_all("SELECT name_en, category, contact_number FROM emergency_services WHERE is_active = 1")
        citizens = db.query_all(
            "SELECT full_name, voter_id, ward, phone, approval_status FROM citizen_accounts ORDER BY created_at DESC LIMIT 20"
        )
        return {
            "counts": {
                "complaints": snap["complaints"],
                "certificates": snap["certificates"],
                "works": {k: v for k, v in snap["works"].items() if k != "items"},
                "schemes_active": snap["schemes"]["Active"],
                "finance": snap["finance"],
                "upcoming_meetings": snap["meetings_upcoming"],
            },
            "overdue_complaints": self.analytics_repo.get_overdue_complaints()[:10],
            "ward_complaint_stats": self.analytics_repo.get_complaint_stats_by_ward()[:20],
            "recent_complaints": snap["recent_complaints"],
            "works": self.analytics_repo.get_delayed_or_costly_works()[:10],
            "finance_summary": self.analytics_repo.get_financial_summary(),
            "recent_certificates": pending_certs,
            "recent_esign_requests": sign_reqs,
            "registered_citizens": citizens,
            "emergency_services": emg,
        }

    # ------------------------------------------------------------------
    # AIService Methods
    # ------------------------------------------------------------------
    def triage_complaint(self, text: str, image_path: str | None = None) -> ComplaintTriageResult:
        if self.settings.has_groq:
            prompt = (
                f"{TRIAGE_SYSTEM_PROMPT}\n\n"
                "Return ONLY valid JSON with exact keys: "
                "category (one of Road, Water Supply, Street Light, Sanitation, Drainage, Environment, Animal Control, Other), "
                "assigned_department, priority (Low|Medium|High|Urgent), suggested_sla_days (int 1..30), "
                "english_summary, marathi_summary, ai_reasoning."
            )
            raw = self._call_groq(
                [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": f"Complaint text:\n{text}"},
                ],
                max_tokens=500,
                json_mode=True,
            )
            if raw:
                try:
                    return ComplaintTriageResult.model_validate_json(_extract_json_block(raw))
                except Exception:
                    pass

        if self._client:
            try:
                from google.genai import types

                contents: list[Any] = [f"Complaint text:\n{text}"]
                if image_path and Path(image_path).exists():
                    img_bytes = Path(image_path).read_bytes()
                    mime = "image/png" if image_path.lower().endswith(".png") else "image/jpeg"
                    contents.append(types.Part.from_bytes(data=img_bytes, mime_type=mime))

                resp = self._client.models.generate_content(
                    model=self.settings.gemini_model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=TRIAGE_SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        response_schema=ComplaintTriageResult,
                    ),
                )
                return ComplaintTriageResult.model_validate_json(resp.text)
            except Exception:
                pass
        return self.fallback.triage_complaint(text, image_path)

    def compute_embedding(self, text: str) -> list[float] | None:
        if not self._client:
            return None
        try:
            resp = self._client.models.embed_content(
                model=self.settings.gemini_embedding_model,
                contents=text,
            )
            return list(resp.embeddings[0].values)
        except Exception:
            return None

    def detect_duplicates(self, description: str, ward: int) -> DuplicateCheckResult:
        emb = self.compute_embedding(description)
        if emb and self.cloud.is_configured:
            try:
                cloud_matches = self.cloud.match_similar_complaints(emb, ward)
                if cloud_matches:
                    return DuplicateCheckResult(
                        has_potential_duplicate=True,
                        matches=[
                            DuplicateMatch(
                                complaint_id=str(m["id"]),
                                ticket_number=m["ticket_number"],
                                title=m["title"],
                                status=m["status"],
                                similarity_score=round(float(m["similarity"]), 2),
                            )
                            for m in cloud_matches
                        ],
                    )
            except Exception:
                pass

        if emb:
            local_rows = self.complaint_repo.list_open_for_ward(ward=ward, days_back=14)
            matches: list[DuplicateMatch] = []
            for row in local_rows:
                row_emb = row.get("embedding")
                if row_emb and len(row_emb) == len(emb):
                    sim = self._cosine(emb, row_emb)
                    if sim >= 0.78:
                        matches.append(
                            DuplicateMatch(
                                complaint_id=row["id"],
                                ticket_number=row["ticket_number"],
                                title=row["title"],
                                status=row["status"],
                                similarity_score=round(sim, 2),
                            )
                        )
            if matches:
                return DuplicateCheckResult(has_potential_duplicate=True, matches=matches)

        return self.fallback.detect_duplicates(description, ward)

    def draft_marathi_notice(self, rough_note: str, category: str = "General") -> NoticeDraftResult:
        if self.settings.has_groq:
            prompt = (
                f"{NOTICE_DRAFTER_PROMPT}\n\n"
                "Return ONLY valid JSON with exact keys: title_en, title_mr, body_en, body_mr, "
                "sms_text_mr (<=155 chars), sms_text_en (<=155 chars)."
            )
            raw = self._call_groq(
                [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": f"Category: {category}\nRough admin note: {rough_note}"},
                ],
                max_tokens=700,
                json_mode=True,
            )
            if raw:
                try:
                    data = json.loads(_extract_json_block(raw))
                    data["sms_text_mr"] = str(data.get("sms_text_mr") or "")[:160]
                    data["sms_text_en"] = str(data.get("sms_text_en") or "")[:160]
                    return NoticeDraftResult.model_validate(data)
                except Exception:
                    pass

        if self._client:
            try:
                from google.genai import types

                resp = self._client.models.generate_content(
                    model=self.settings.gemini_model,
                    contents=f"Category: {category}\nRough admin note: {rough_note}",
                    config=types.GenerateContentConfig(
                        system_instruction=NOTICE_DRAFTER_PROMPT,
                        response_mime_type="application/json",
                        response_schema=NoticeDraftResult,
                    ),
                )
                return NoticeDraftResult.model_validate_json(resp.text)
            except Exception:
                pass
        return self.fallback.draft_marathi_notice(rough_note, category)

    def generate_monthly_brief(self, stats_snapshot: dict[str, Any]) -> MonthlyBriefResult:
        if self.settings.has_groq:
            compact = json.dumps(stats_snapshot, default=str, ensure_ascii=False)[:6000]
            prompt = (
                f"{MONTHLY_BRIEF_PROMPT}\n\n"
                "Return ONLY valid JSON with exact keys: period_label, executive_summary_en, executive_summary_mr, "
                "key_highlights (array of strings), overdue_attention_items (array of strings), recommendations_mr (array of strings)."
            )
            raw = self._call_groq(
                [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": f"Live Panchayat Data Snapshot:\n{compact}"},
                ],
                max_tokens=1100,
                json_mode=True,
            )
            if raw:
                try:
                    return MonthlyBriefResult.model_validate_json(_extract_json_block(raw))
                except Exception:
                    pass

        if self._client:
            try:
                from google.genai import types

                compact = json.dumps(stats_snapshot, default=str, ensure_ascii=False)
                resp = self._client.models.generate_content(
                    model=self.settings.gemini_model,
                    contents=f"Live Panchayat Data Snapshot:\n{compact}",
                    config=types.GenerateContentConfig(
                        system_instruction=MONTHLY_BRIEF_PROMPT,
                        response_mime_type="application/json",
                        response_schema=MonthlyBriefResult,
                    ),
                )
                return MonthlyBriefResult.model_validate_json(resp.text)
            except Exception:
                pass
        return self.fallback.generate_monthly_brief(stats_snapshot)

    def ask_copilot(self, query: str, lang: str = "en") -> CopilotResponse:
        context = self._live_admin_context()
        lang_hint = "Marathi (Devanagari script)" if lang == "mr" else "clear concise English"

        if self.settings.has_groq:
            raw = self._call_groq(
                [
                    {
                        "role": "system",
                        "content": (
                            "You are the Mazi Grampanchayat Admin AI Copilot assisting the Sarpanch and Gram Sevak. "
                            f"Answer accurately in {lang_hint} (match user's language if they write in Marathi/Hinglish/English) "
                            "grounded in this live Grampanchayat database context. "
                            "FORMATTING RULES (strict — output displays inside a narrow 340px sidebar):\n"
                            "1. NEVER use Markdown pipe tables (| col | col |). Present items as clean short bullet points instead.\n"
                            "2. Start with a 1-line bold direct answer.\n"
                            "3. Group supporting facts under 1-2 short headings with neat bullets (`- **Label:** detail`).\n"
                            "4. Keep total answer concise, clear, and easy to scan."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Live Panchayat DB Snapshot:\n{json.dumps(context, default=str, ensure_ascii=False)}\n\nQuestion: {query}",
                    },
                ],
                max_tokens=850,
                json_mode=False,
            )
            if raw:
                return CopilotResponse(
                    answer_text=raw,
                    tools_used=[f"Groq {self.settings.groq_model}", "Live SQLite DB"],
                    suggested_followups=[],
                )

        if self._client:
            try:
                from google.genai import types

                resp = self._client.models.generate_content(
                    model=self.settings.gemini_model,
                    contents=(
                        f"Answer the official's question in {lang_hint} concisely using ONLY this live Panchayat DB snapshot:\n"
                        f"{json.dumps(context, default=str, ensure_ascii=False)}\n\nQuestion: {query}"
                    ),
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=CopilotResponse,
                    ),
                )
                return CopilotResponse.model_validate_json(resp.text)
            except Exception:
                pass
        return self.fallback.ask_copilot(query, lang)

    def chat_villager(self, query: str, lang: str = "mr", history: list[dict[str, str]] | None = None) -> str:
        """Dedicated bilingual Groq response for Villager Web Portal (Gram Mitra AI)."""
        if self.settings.has_groq:
            context = self._live_admin_context()
            db = self.analytics_repo.db
            context["schemes"] = db.query_all(
                "SELECT name_en, name_mr, category, benefit_amount_text, eligibility_mr FROM schemes WHERE is_active = 1 LIMIT 10"
            )
            context["notices"] = db.query_all(
                "SELECT title_en, title_mr, body_mr, target_audience FROM notices WHERE status = 'Sent' ORDER BY created_at DESC LIMIT 6"
            )
            context["utilities"] = db.query_all("SELECT label_en, label_mr, status, detail_mr FROM utility_status")
            context["gram_sabha"] = db.query_all("SELECT title_en, title_mr, meeting_date, venue FROM gram_sabha_meetings LIMIT 5")

            lang_pref = "polite Marathi (Devanagari)" if lang == "mr" else "clear helpful English"
            msgs: list[dict[str, str]] = [
                {
                    "role": "system",
                    "content": (
                        "You are 'Gram Mitra AI' (ग्राम मित्र), the friendly 24x7 Grampanchayat citizen assistant. "
                        f"Default language: {lang_pref} (if user writes in English, reply in English; if Marathi or Hinglish, reply in Marathi). "
                        "Use the live village database below to answer questions about complaint tickets, certificates/Dakhle, government schemes, "
                        "emergency numbers, village budget/works, notices, water/power status, and Gram Sabha.\n"
                        "FORMATTING RULES (displays on mobile screen): NEVER use Markdown pipe tables (|---|). "
                        "Write a friendly direct answer first, followed by short crisp bullets (`• **Topic:** detail`). Keep it concise.\n\n"
                        f"LIVE VILLAGE DATA:\n{json.dumps(context, default=str, ensure_ascii=False)}"
                    ),
                }
            ]
            for h in (history or [])[-6:]:
                role = "assistant" if h.get("role") == "bot" else "user"
                if h.get("text"):
                    msgs.append({"role": role, "content": h["text"]})
            msgs.append({"role": "user", "content": query})

            raw = self._call_groq(msgs, max_tokens=750, json_mode=False)
            if raw:
                return raw
        return self.fallback.ask_copilot(query, lang).answer_text

    def transcribe_audio(self, audio_bytes: bytes, filename: str = "voice.webm", language: str = "mr") -> str:
        """Transcribe Marathi or English speech accurately via Groq Whisper (whisper-large-v3-turbo)."""
        keys = self._groq_keys()
        if not keys or not audio_bytes:
            return ""
        import httpx

        lang_code = "mr" if str(language).lower().startswith("mr") else "en"
        mime = "audio/wav" if filename.endswith(".wav") else ("audio/mp4" if filename.endswith(".m4a") else "audio/webm")
        for key in keys:
            try:
                resp = httpx.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {key}"},
                    files={"file": (filename, audio_bytes, mime)},
                    data={
                        "model": "whisper-large-v3-turbo",
                        "language": lang_code,
                        "prompt": "ग्रामपंचायत, पाणीपुरवठा, रस्ता, कचरा, दिवा, वॉर्ड, नळ, तक्रार" if lang_code == "mr" else "Grampanchayat village complaint ward water road streetlight",
                    },
                    timeout=25.0,
                )
                if resp.status_code == 200:
                    txt = str(resp.json().get("text") or "").strip()
                    if txt:
                        return txt
            except Exception:
                continue
        return ""

    @staticmethod
    def _cosine(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        na = math.sqrt(sum(x * x for x in a))
        nb = math.sqrt(sum(y * y for y in b))
        return dot / (na * nb) if na and nb else 0.0
