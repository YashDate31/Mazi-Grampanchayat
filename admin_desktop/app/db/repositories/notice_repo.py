"""Repository for Notices & Alerts Broadcast Hub."""

from __future__ import annotations

import uuid
from typing import Any

from app.db.models import utc_now_iso
from app.db.sqlite_manager import SQLiteManager


class NoticeRepository:
    def __init__(self, db: SQLiteManager) -> None:
        self.db = db

    def list_all(self, channel_filter: str = "All") -> list[dict[str, Any]]:
        sql = "SELECT * FROM notices WHERE 1=1"
        params: list[Any] = []
        if channel_filter == "SMS":
            sql += " AND channel IN ('SMS', 'Both')"
        elif channel_filter == "WhatsApp":
            sql += " AND channel = 'WhatsApp'"
        sql += " ORDER BY created_at DESC"
        return self.db.query_all(sql, tuple(params))

    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        nid = str(uuid.uuid4())
        now = utc_now_iso()
        status = data.get("status", "Sent")
        sent_at = now if status == "Sent" else None
        self.db.execute(
            """
            INSERT INTO notices (
                id, title_en, title_mr, body_en, body_mr, sms_text_mr, sms_text_en,
                category, target_audience, channel, status, is_urgent, scheduled_at,
                sent_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                nid,
                data["title_en"],
                data["title_mr"],
                data["body_en"],
                data["body_mr"],
                data.get("sms_text_mr", "")[:160],
                data.get("sms_text_en", "")[:160],
                data.get("category", "General"),
                data.get("target_audience", "All Villagers"),
                data.get("channel", "Both"),
                status,
                1 if data.get("is_urgent") else 0,
                data.get("scheduled_at"),
                sent_at,
                now,
                now,
            ),
        )
        row = self.db.query_one("SELECT * FROM notices WHERE id = ?", (nid,))
        assert row is not None
        self.db.enqueue_sync("notices", nid, "UPSERT", {
            "id": nid,
            "title_en": row["title_en"],
            "title_mr": row["title_mr"],
            "body_en": row["body_en"],
            "body_mr": row["body_mr"],
            "sms_text_mr": row["sms_text_mr"],
            "sms_text_en": row["sms_text_en"],
            "category": row["category"],
            "target_audience": row["target_audience"],
            "channel": row["channel"],
            "status": row["status"],
            "is_urgent": bool(row["is_urgent"]),
            "sent_at": row["sent_at"],
            "created_at": now,
            "updated_at": now,
        })
        return row
