"""Lightweight local HTTP bridge so Villager Web App & Admin Desktop share live SQLite."""

from __future__ import annotations

import json
import re
import threading
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.db.models import utc_now_iso
from app.db.repositories.analytics_repo import AnalyticsRepository
from app.db.repositories.complaint_repo import ComplaintRepository
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.db.sqlite_manager import SQLiteManager
from app.services.ai.base import AIService
from app.services.ai.mock_ai_service import MockAIService
from app.services.sms.sms_service import SMSService


class WebComplaintIn(BaseModel):
    citizen_name: str
    citizen_phone: str
    ward: int
    location_text: str
    category: str
    title: str
    description: str
    photo_urls: list[str] = []
    lang: str = "mr"


class FeedbackIn(BaseModel):
    rating: int
    feedback: str = ""


class VerifyResolutionIn(BaseModel):
    confirmed: bool
    note: str = ""


class WorkAuditIn(BaseModel):
    verified: bool


class VoiceTriageIn(BaseModel):
    text: str


class WebChatIn(BaseModel):
    query: str
    lang: str = "mr"
    history: list[dict[str, str]] = []


class VoiceTranscribeIn(BaseModel):
    audio_b64: str
    mime_type: str = "audio/webm"
    lang: str = "mr"


class TaxPayUpiIn(BaseModel):
    paid_amount: float
    utr_ref: str


class WebCertIn(BaseModel):
    applicant_name: str
    applicant_phone: str
    ward: int
    certificate_type: str
    docs: list[str] = []
    uploaded_docs: list[dict[str, Any]] = []


class SignRequestIn(BaseModel):
    citizen_name: str
    citizen_phone: str
    ward: int = 1
    document_title: str
    signatory_role: str = "Sarpanch"
    citizen_notes: str = ""
    original_doc_name: str = ""
    original_doc_data_url: str = ""


class CitizenRegisterIn(BaseModel):
    full_name: str
    voter_id: str
    password: str
    phone: str = ""
    ward: int = 1
    photo_data_url: str = ""


class CitizenLoginIn(BaseModel):
    identifier: str
    password: str


def create_bridge_app(
    db: SQLiteManager,
    ai_service: AIService | None = None,
    sms_service: SMSService | None = None,
) -> FastAPI:
    app = FastAPI(title="Mazi Grampanchayat Local Sync Bridge", version="1.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    comp_repo = ComplaintRepository(db)
    scaffold_repo = ScaffoldRepositories(db)
    analytics_repo = AnalyticsRepository(db)
    ai = ai_service or MockAIService(comp_repo, analytics_repo)

    def _send_sms_async(fn: Any, *args: Any, **kwargs: Any) -> None:
        if sms_service is None:
            return
        def _run() -> None:
            try:
                fn(*args, **kwargs)
            except Exception as exc:
                print(f"[BridgeSMS Error] {exc}")
        threading.Thread(target=_run, daemon=True, name="BridgeSMS").start()

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "mode": "local_sqlite_bridge"}

    @app.get("/api/snapshot")
    def snapshot() -> dict[str, Any]:
        village = scaffold_repo.get_village_profile()
        complaints = comp_repo.list_all()
        timelines = db.query_all("SELECT * FROM complaint_timeline ORDER BY created_at ASC")
        tl_by_cmp: dict[str, list[dict[str, Any]]] = {}
        for t in timelines:
            tl_by_cmp.setdefault(t["complaint_id"], []).append(t)
        for c in complaints:
            c["timeline"] = tl_by_cmp.get(c["id"], [])

        works = db.query_all("SELECT * FROM works ORDER BY updated_at DESC")
        for w in works:
            w["photo_urls"] = json.loads(w.get("photo_urls_json") or "[]")

        schemes = db.query_all("SELECT * FROM schemes WHERE is_active = 1 ORDER BY updated_at DESC")
        for s in schemes:
            s["required_documents_en"] = json.loads(s.get("required_documents_en_json") or "[]")
            s["required_documents_mr"] = json.loads(s.get("required_documents_mr_json") or "[]")
            s["eligibility_tags"] = json.loads(s.get("eligibility_tags_json") or "[]")

        notices = db.query_all("SELECT * FROM notices WHERE status = 'Sent' ORDER BY created_at DESC")
        certificates = scaffold_repo.list_certificates()
        for cert in certificates:
            cert["submitted_doc_checklist"] = cert.get("docs", [])

        finance = scaffold_repo.list_finance()
        waste = scaffold_repo.list_waste_schedules()
        sabha = scaffold_repo.list_gram_sabha()
        for m in sabha:
            m["agenda_items"] = m.get("agenda", [])
            m["is_past"] = bool(m.get("is_past"))
        utilities = scaffold_repo.list_utilities()
        emergency_services = scaffold_repo.list_emergency_services(active_only=True)
        sign_requests = scaffold_repo.list_sign_requests()
        tax_assessments = scaffold_repo.list_tax_assessments()
        office_upi_id = scaffold_repo.get_config("office_upi_id", "grampanchayat.awasari@sbi")

        return {
            "village": village,
            "complaints": complaints,
            "works": works,
            "schemes": schemes,
            "notices": notices,
            "certificates": certificates,
            "finance": finance,
            "waste": waste,
            "sabha": sabha,
            "utilities": utilities,
            "emergency_services": emergency_services,
            "sign_requests": sign_requests,
            "tax_assessments": tax_assessments,
            "office_upi_id": office_upi_id,
        }

    @app.post("/api/ai/triage")
    def voice_triage(payload: VoiceTriageIn) -> dict[str, Any]:
        res = ai.triage_complaint(payload.text)
        ward_match = re.search(r"(?:ward|वॉर्ड)\s*(\d+)", payload.text, flags=re.IGNORECASE)
        return {
            **res.model_dump(),
            "detected_ward": int(ward_match.group(1)) if ward_match else 3,
        }

    @app.post("/api/ai/chat")
    def villager_chat(payload: WebChatIn) -> dict[str, Any]:
        if hasattr(ai, "chat_villager"):
            ans = ai.chat_villager(payload.query, lang=payload.lang, history=payload.history)  # type: ignore[attr-defined]
        else:
            ans = ai.ask_copilot(payload.query, lang=payload.lang).answer_text
        return {"reply": ans, "provider": ai.provider_name}

    @app.post("/api/ai/transcribe")
    def transcribe_voice(payload: VoiceTranscribeIn) -> dict[str, Any]:
        import base64 as _b64

        raw_b64 = payload.audio_b64.split(",", 1)[-1].strip()
        try:
            audio_bytes = _b64.b64decode(raw_b64)
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Invalid base64 audio payload") from exc
        if not audio_bytes:
            raise HTTPException(status_code=400, detail="Audio payload is empty")
        ext = "wav" if "wav" in payload.mime_type else ("m4a" if "mp4" in payload.mime_type else "webm")
        text = ""
        if hasattr(ai, "transcribe_audio"):
            text = ai.transcribe_audio(audio_bytes, filename=f"voice.{ext}", language=payload.lang)  # type: ignore[attr-defined]
        return {"text": text, "model": "whisper-large-v3-turbo" if text else "unavailable"}

    @app.get("/api/verify/{token}")
    def verify_token(token: str) -> dict[str, Any]:
        res = scaffold_repo.verify_document_token(token)
        if not res:
            raise HTTPException(status_code=404, detail="Certificate / Hash token not found in official records.")
        return res

    @app.post("/api/tax/{tax_id}/submit-upi")
    def submit_tax_upi(tax_id: str, payload: TaxPayUpiIn) -> dict[str, Any]:
        if not payload.utr_ref.strip():
            raise HTTPException(status_code=400, detail="UPI UTR reference number is required.")
        updated = scaffold_repo.submit_tax_payment_claim(tax_id, payload.paid_amount, payload.utr_ref)
        if not updated:
            raise HTTPException(status_code=404, detail="Tax assessment record not found.")
        return updated

    @app.post("/api/complaints")
    def create_complaint(payload: WebComplaintIn) -> dict[str, Any]:
        dept_map = {
            "Water Supply": "Water Dept.",
            "Street Light": "Electricity Dept.",
            "Road": "Road Dept.",
            "Sanitation": "Sanitation Worker",
            "Drainage": "Gram Sevak",
            "Environment": "Forestry Dept.",
            "Animal Control": "Animal Control",
        }
        sla_days = 2 if payload.category in ("Water Supply", "Sanitation") else 3
        priority = "Urgent" if payload.category == "Water Supply" else "Medium"
        created = comp_repo.create(
            {
                "citizen_name": payload.citizen_name,
                "citizen_phone": payload.citizen_phone,
                "citizen_preferred_lang": payload.lang,
                "ward": payload.ward,
                "location_text": payload.location_text,
                "category": payload.category,
                "title": payload.title,
                "title_mr": payload.title,
                "description": payload.description,
                "description_mr": payload.description,
                "photo_urls": payload.photo_urls,
                "assigned_department": dept_map.get(payload.category, "Gram Sevak"),
                "priority": priority,
                "sla_days": sla_days,
            },
            actor_name=payload.citizen_name,
        )
        db.execute("UPDATE complaints SET source_channel = 'web' WHERE id = ?", (created["id"],))
        created["source_channel"] = "web"
        if sms_service is not None and created.get("citizen_phone"):
            _send_sms_async(
                sms_service.notify_complaint_created,
                phone=created["citizen_phone"],
                ticket_no=created["ticket_number"],
                department=created["assigned_department"],
                sla_date=created["sla_deadline"],
                lang=created.get("citizen_preferred_lang", payload.lang),
                complaint_id=created["id"],
            )
        return created

    @app.post("/api/complaints/{complaint_id}/feedback")
    def submit_feedback(complaint_id: str, payload: FeedbackIn) -> dict[str, Any]:
        row = comp_repo.get_by_id(complaint_id)
        if not row:
            raise HTTPException(status_code=404, detail="Complaint not found")
        db.execute(
            "UPDATE complaints SET citizen_rating = ?, citizen_feedback = ?, updated_at = ? WHERE id = ?",
            (max(1, min(5, payload.rating)), payload.feedback.strip(), utc_now_iso(), complaint_id),
        )
        return comp_repo.get_by_id(complaint_id) or row

    @app.post("/api/complaints/{complaint_id}/verify")
    def verify_resolution(complaint_id: str, payload: VerifyResolutionIn) -> dict[str, Any]:
        updated = comp_repo.citizen_verify_resolution(complaint_id, payload.confirmed, payload.note)
        if not updated:
            raise HTTPException(status_code=404, detail="Complaint not found")
        return updated

    @app.post("/api/works/{work_id}/audit")
    def audit_work(work_id: str, payload: WorkAuditIn) -> dict[str, Any]:
        updated = scaffold_repo.record_work_audit(work_id, payload.verified)
        if not updated:
            raise HTTPException(status_code=404, detail="Work not found")
        return updated

    @app.post("/api/certificates")
    def create_certificate(payload: WebCertIn) -> dict[str, Any]:
        created = scaffold_repo.create_certificate(
            {
                "applicant_name": payload.applicant_name,
                "applicant_phone": payload.applicant_phone,
                "ward": payload.ward,
                "certificate_type": payload.certificate_type,
                "docs": payload.docs,
                "uploaded_docs": payload.uploaded_docs,
                "remarks": "Submitted via Villager Web App",
            }
        )
        created["submitted_doc_checklist"] = created.get("docs", [])
        return created

    @app.post("/api/sign-requests")
    def create_sign_request(payload: SignRequestIn) -> dict[str, Any]:
        if not payload.citizen_name.strip() or not payload.document_title.strip():
            raise HTTPException(status_code=400, detail="Citizen name and document title are required.")
        return scaffold_repo.create_sign_request(payload.model_dump())

    @app.post("/api/citizens/register")
    def register_citizen(payload: CitizenRegisterIn) -> dict[str, Any]:
        if not payload.full_name.strip() or not payload.voter_id.strip() or not payload.password:
            raise HTTPException(status_code=400, detail="Name, Voter ID, and password are required.")
        try:
            user = scaffold_repo.register_citizen_account(payload.model_dump())
            return {"status": "Pending", "user": user}
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/citizens/login")
    def login_citizen(payload: CitizenLoginIn) -> dict[str, Any]:
        outcome, user = scaffold_repo.authenticate_citizen(payload.identifier, payload.password)
        if outcome == "not_found":
            raise HTTPException(status_code=404, detail="Account not found. Please register first.")
        if outcome == "wrong_password":
            raise HTTPException(status_code=401, detail="Incorrect password.")
        assert user is not None
        return {"status": user["approval_status"], "user": user}

    @app.get("/api/citizens/status/{voter_id}")
    def citizen_status(voter_id: str) -> dict[str, Any]:
        user = scaffold_repo.get_citizen_account_by_voter_id(voter_id)
        if not user:
            raise HTTPException(status_code=404, detail="Voter ID not found.")
        return {"status": user["approval_status"], "user": user}

    return app


def start_local_bridge_thread(
    db: SQLiteManager,
    port: int = 8787,
    ai_service: AIService | None = None,
    host: str = "127.0.0.1",
    sms_service: SMSService | None = None,
) -> threading.Thread | None:
    """Start Uvicorn in a daemon thread; silently skips if port is already bound."""
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if sock.connect_ex(("127.0.0.1", port)) == 0:
            return None

    import uvicorn

    bridge_app = create_bridge_app(db, ai_service=ai_service, sms_service=sms_service)
    config = uvicorn.Config(bridge_app, host=host, port=port, log_level="warning")
    server = uvicorn.Server(config)

    thread = threading.Thread(target=server.run, daemon=True, name="MaziGPLocalBridge")
    thread.start()
    return thread
