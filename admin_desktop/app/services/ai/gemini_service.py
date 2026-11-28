"""Google Gemini Free Tier AIService with automatic ₹0 Mock fallback."""

from __future__ import annotations

import json
import math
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


class GeminiAIService(AIService):
    """Uses google-genai Free Tier; silently falls back to MockAIService if offline/quota-hit."""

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
        return f"Gemini ({self.settings.gemini_model})" if self._client else self.fallback.provider_name

    def triage_complaint(self, text: str, image_path: str | None = None) -> ComplaintTriageResult:
        if not self._client:
            return self.fallback.triage_complaint(text, image_path)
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
        if not self._client:
            return self.fallback.draft_marathi_notice(rough_note, category)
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
            return self.fallback.draft_marathi_notice(rough_note, category)

    def generate_monthly_brief(self, stats_snapshot: dict[str, Any]) -> MonthlyBriefResult:
        if not self._client:
            return self.fallback.generate_monthly_brief(stats_snapshot)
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
            return self.fallback.generate_monthly_brief(stats_snapshot)

    def ask_copilot(self, query: str, lang: str = "en") -> CopilotResponse:
        if not self._client:
            return self.fallback.ask_copilot(query, lang)
        try:
            from google.genai import types

            # Ground Gemini with live read-only DB context
            context = {
                "overdue_complaints": self.analytics_repo.get_overdue_complaints(),
                "ward_complaint_stats": self.analytics_repo.get_complaint_stats_by_ward(),
                "works": self.analytics_repo.get_delayed_or_costly_works(),
                "finance": self.analytics_repo.get_financial_summary(),
            }
            lang_hint = "Marathi (Devanagari)" if lang == "mr" else "English"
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
            return self.fallback.ask_copilot(query, lang)

    @staticmethod
    def _cosine(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        na = math.sqrt(sum(x * x for x in a))
        nb = math.sqrt(sum(y * y for y in b))
        return dot / (na * nb) if na and nb else 0.0
