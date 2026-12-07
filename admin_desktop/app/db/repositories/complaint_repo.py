"""Repository for Complaints and Complaint Timeline with automatic sync queuing."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from app.db.models import utc_now_iso
from app.db.sqlite_manager import SQLiteManager


STATUS_STAGE_LABELS = {
    "Pending": ("Complaint Registered", "तक्रार नोंदवली"),
    "In Progress": ("Work In Progress", "काम सुरू झाले"),
    "Resolved": ("Work Completed & Resolved", "काम पूर्ण आणि तक्रार निकाली"),
    "Rejected": ("Complaint Closed / Rejected", "तक्रार नाकारली / बंद"),
}


class ComplaintRepository:
    def __init__(self, db: SQLiteManager) -> None:
        self.db = db

    def list_all(
        self,
        search: str = "",
        category: str = "All",
        ward: str = "All",
        status: str = "All",
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM complaints WHERE 1=1"
        params: list[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            sql += " AND (ticket_number LIKE ? OR title LIKE ? OR title_mr LIKE ? OR citizen_name LIKE ? OR citizen_phone LIKE ?)"
            params.extend([like, like, like, like, like])
        if category != "All":
            sql += " AND category = ?"
            params.append(category)
        if ward != "All":
            sql += " AND ward = ?"
            params.append(int(ward.replace("Ward ", "")))
        if status != "All":
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY created_at DESC"
        rows = self.db.query_all(sql, tuple(params))
        return [self._hydrate_row(r) for r in rows]

    def _hydrate_row(self, row: dict[str, Any]) -> dict[str, Any]:
        row["photo_urls"] = json.loads(row.get("photo_urls_json") or "[]")
        row["after_photo_urls"] = json.loads(row.get("after_photo_urls_json") or "[]")
        cv = row.get("citizen_verified")
        row["citizen_verified"] = None if cv is None else bool(cv)
        row["is_overdue"] = self._is_overdue(row)
        return row

    def get_by_id(self, complaint_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM complaints WHERE id = ?", (complaint_id,))
        if not row:
            return None
        self._hydrate_row(row)
        row["timeline"] = self.db.query_all(
            "SELECT * FROM complaint_timeline WHERE complaint_id = ? ORDER BY created_at ASC",
            (complaint_id,),
        )
        return row

    def counts_summary(self) -> dict[str, int]:
        rows = self.db.query_all("SELECT status, COUNT(*) AS cnt FROM complaints GROUP BY status")
        counts = {"Total": 0, "Pending": 0, "In Progress": 0, "Resolved": 0, "Rejected": 0}
        for r in rows:
            st = r["status"]
            cnt = int(r["cnt"])
            counts[st] = cnt
            counts["Total"] += cnt
        return counts

    def next_ticket_number(self) -> str:
        year = datetime.now().year
        row = self.db.query_one(
            "SELECT COUNT(*) AS cnt FROM complaints"
        )
        seq = (int(row["cnt"]) if row else 0) + 482
        return f"#GP{year}-{seq:04d}"

    def create(self, data: dict[str, Any], actor_name: str = "Official") -> dict[str, Any]:
        cid = str(uuid.uuid4())
        now = utc_now_iso()
        sla_days = int(data.get("sla_days", 3))
        sla_deadline = (datetime.now(timezone.utc) + timedelta(days=sla_days)).isoformat()
        ticket = data.get("ticket_number") or self.next_ticket_number()
        photo_urls = data.get("photo_urls", [])
        embedding = data.get("embedding")

        self.db.execute(
            """
            INSERT INTO complaints (
                id, ticket_number, citizen_name, citizen_phone, citizen_preferred_lang,
                ward, location_text, category, title, title_mr, description, description_mr,
                photo_urls_json, priority, status, assigned_department, sla_deadline,
                ai_summary_en, ai_summary_mr, ai_reasoning, is_ai_triaged, embedding_json,
                source_channel, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cid,
                ticket,
                data["citizen_name"],
                data["citizen_phone"],
                data.get("citizen_preferred_lang", "mr"),
                int(data["ward"]),
                data["location_text"],
                data["category"],
                data["title"],
                data.get("title_mr", data["title"]),
                data["description"],
                data.get("description_mr", data["description"]),
                json.dumps(photo_urls, ensure_ascii=False),
                data.get("priority", "Medium"),
                data.get("status", "Pending"),
                data.get("assigned_department", "Gram Sevak"),
                sla_deadline,
                data.get("ai_summary_en", ""),
                data.get("ai_summary_mr", ""),
                data.get("ai_reasoning", ""),
                1 if data.get("is_ai_triaged") else 0,
                json.dumps(embedding) if embedding else None,
                "admin",
                now,
                now,
            ),
        )

        tl_id = str(uuid.uuid4())
        self.db.execute(
            """
            INSERT INTO complaint_timeline (
                id, complaint_id, status, stage_title_en, stage_title_mr, note, actor_name, created_at
            ) VALUES (?, ?, 'Pending', 'Complaint Registered', 'तक्रार नोंदवली', ?, ?, ?)
            """,
            (tl_id, cid, f"Assigned to {data.get('assigned_department', 'Gram Sevak')}", actor_name, now),
        )

        created = self.get_by_id(cid)
        assert created is not None
        self.db.enqueue_sync("complaints", cid, "UPSERT", self._cloud_payload(created, embedding))
        return created

    def update_status_or_assignment(
        self,
        complaint_id: str,
        status: str,
        assigned_department: str,
        priority: str,
        resolution_notes: str,
        actor_name: str,
        after_photo_urls: list[str] | None = None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        resolved_at = now if status == "Resolved" else None
        if after_photo_urls is not None:
            self.db.execute(
                """
                UPDATE complaints
                SET status = ?, assigned_department = ?, priority = ?,
                    resolution_notes = ?, resolved_at = COALESCE(?, resolved_at),
                    after_photo_urls_json = ?, citizen_verified = NULL, updated_at = ?
                WHERE id = ?
                """,
                (
                    status,
                    assigned_department,
                    priority,
                    resolution_notes,
                    resolved_at,
                    json.dumps(after_photo_urls),
                    now,
                    complaint_id,
                ),
            )
        else:
            self.db.execute(
                """
                UPDATE complaints
                SET status = ?, assigned_department = ?, priority = ?,
                    resolution_notes = ?, resolved_at = COALESCE(?, resolved_at), updated_at = ?
                WHERE id = ?
                """,
                (status, assigned_department, priority, resolution_notes, resolved_at, now, complaint_id),
            )
        en_lbl, mr_lbl = STATUS_STAGE_LABELS.get(status, (status, status))
        note = resolution_notes.strip() or f"Assigned: {assigned_department}"
        self.db.execute(
            """
            INSERT INTO complaint_timeline (
                id, complaint_id, status, stage_title_en, stage_title_mr, note, actor_name, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (str(uuid.uuid4()), complaint_id, status, en_lbl, mr_lbl, note, actor_name, now),
        )
        updated = self.get_by_id(complaint_id)
        assert updated is not None
        self.db.enqueue_sync("complaints", complaint_id, "UPSERT", self._cloud_payload(updated))
        return updated

    def citizen_verify_resolution(self, complaint_id: str, confirmed: bool, note: str = "") -> dict[str, Any] | None:
        now = utc_now_iso()
        if confirmed:
            self.db.execute(
                "UPDATE complaints SET status = 'Resolved', citizen_verified = 1, updated_at = ? WHERE id = ?",
                (now, complaint_id),
            )
            self.db.execute(
                """
                INSERT INTO complaint_timeline (
                    id, complaint_id, status, stage_title_en, stage_title_mr, note, actor_name, created_at
                ) VALUES (?, ?, 'Resolved', 'Citizen Verified Resolution', 'नागरिकाने काम पूर्ण असल्याची पुष्टी केली', ?, 'Citizen', ?)
                """,
                (str(uuid.uuid4()), complaint_id, note or "Confirmed fixed by citizen.", now),
            )
        else:
            self.db.execute(
                "UPDATE complaints SET status = 'Pending', citizen_verified = 0, updated_at = ? WHERE id = ?",
                (now, complaint_id),
            )
            self.db.execute(
                """
                INSERT INTO complaint_timeline (
                    id, complaint_id, status, stage_title_en, stage_title_mr, note, actor_name, created_at
                ) VALUES (?, ?, 'Pending', 'Re-opened by Citizen', 'काम अपूर्ण असल्याने नागरिकाने तक्रार पुन्हा उघडली', ?, 'Citizen', ?)
                """,
                (str(uuid.uuid4()), complaint_id, note or "Citizen reported issue is not resolved.", now),
            )
        return self.get_by_id(complaint_id)

    def delete(self, complaint_id: str) -> None:
        self.db.execute("DELETE FROM complaints WHERE id = ?", (complaint_id,))
        self.db.enqueue_sync("complaints", complaint_id, "DELETE", {"id": complaint_id})

    def list_open_for_ward(self, ward: int, days_back: int = 14) -> list[dict[str, Any]]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days_back)).isoformat()
        rows = self.db.query_all(
            """
            SELECT id, ticket_number, title, description, status, ward, embedding_json, created_at
            FROM complaints
            WHERE ward = ? AND status IN ('Pending', 'In Progress') AND created_at >= ?
            """,
            (ward, cutoff),
        )
        for r in rows:
            r["embedding"] = json.loads(r["embedding_json"]) if r.get("embedding_json") else None
        return rows

    @staticmethod
    def _is_overdue(row: dict[str, Any]) -> bool:
        if row.get("status") in ("Resolved", "Rejected"):
            return False
        try:
            deadline = datetime.fromisoformat(row["sla_deadline"].replace("Z", "+00:00"))
            return datetime.now(timezone.utc) > deadline
        except Exception:
            return False

    @staticmethod
    def _cloud_payload(row: dict[str, Any], embedding: list[float] | None = None) -> dict[str, Any]:
        payload = {
            "id": row["id"],
            "ticket_number": row["ticket_number"],
            "citizen_name": row["citizen_name"],
            "citizen_phone": row["citizen_phone"],
            "citizen_preferred_lang": row.get("citizen_preferred_lang", "mr"),
            "ward": row["ward"],
            "location_text": row["location_text"],
            "category": row["category"],
            "title": row["title"],
            "title_mr": row.get("title_mr", ""),
            "description": row["description"],
            "description_mr": row.get("description_mr", ""),
            "photo_urls": row.get("photo_urls", []),
            "priority": row["priority"],
            "status": row["status"],
            "assigned_department": row.get("assigned_department", ""),
            "sla_deadline": row["sla_deadline"],
            "resolved_at": row.get("resolved_at"),
            "resolution_notes": row.get("resolution_notes", ""),
            "ai_summary_en": row.get("ai_summary_en", ""),
            "ai_summary_mr": row.get("ai_summary_mr", ""),
            "ai_reasoning": row.get("ai_reasoning", ""),
            "is_ai_triaged": bool(row.get("is_ai_triaged", False)),
            "source_channel": row.get("source_channel", "admin"),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
        if embedding:
            payload["embedding"] = embedding
        return payload
