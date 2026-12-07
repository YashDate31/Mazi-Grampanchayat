"""Lightweight local HTTP bridge so Villager Web App & Admin Desktop share live SQLite."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.db.models import utc_now_iso
from app.db.repositories.complaint_repo import ComplaintRepository
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.db.sqlite_manager import SQLiteManager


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


class WebCertIn(BaseModel):
    applicant_name: str
    applicant_phone: str
    ward: int
    certificate_type: str
    docs: list[str] = []


def create_bridge_app(db: SQLiteManager) -> FastAPI:
    app = FastAPI(title="Mazi Grampanchayat Local Sync Bridge", version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    comp_repo = ComplaintRepository(db)
    scaffold_repo = ScaffoldRepositories(db)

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
        }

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
        # Mark source as web so Admin sees citizen web submissions clearly
        db.execute("UPDATE complaints SET source_channel = 'web' WHERE id = ?", (created["id"],))
        created["source_channel"] = "web"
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

    @app.post("/api/certificates")
    def create_certificate(payload: WebCertIn) -> dict[str, Any]:
        created = scaffold_repo.create_certificate(
            {
                "applicant_name": payload.applicant_name,
                "applicant_phone": payload.applicant_phone,
                "ward": payload.ward,
                "certificate_type": payload.certificate_type,
                "docs": payload.docs,
                "remarks": "Submitted via Villager Web App",
            }
        )
        created["submitted_doc_checklist"] = created.get("docs", [])
        return created

    return app


def start_local_bridge_thread(db: SQLiteManager, port: int = 8787) -> threading.Thread | None:
    """Start Uvicorn in a daemon thread; silently skips if port is already bound."""
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if sock.connect_ex(("127.0.0.1", port)) == 0:
            return None

    import uvicorn

    bridge_app = create_bridge_app(db)
    config = uvicorn.Config(bridge_app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)

    thread = threading.Thread(target=server.run, daemon=True, name="MaziGPLocalBridge")
    thread.start()
    return thread
