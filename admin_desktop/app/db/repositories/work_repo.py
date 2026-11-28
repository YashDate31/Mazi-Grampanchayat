"""Repository for Public Works & Tenders."""

from __future__ import annotations

import json
import uuid
from typing import Any

from app.db.models import utc_now_iso
from app.db.sqlite_manager import SQLiteManager


class WorkRepository:
    def __init__(self, db: SQLiteManager) -> None:
        self.db = db

    def list_all(
        self,
        search: str = "",
        ward: str = "All",
        status: str = "All",
        department: str = "All",
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM works WHERE 1=1"
        params: list[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            sql += " AND (title_en LIKE ? OR title_mr LIKE ? OR location_text LIKE ? OR work_code LIKE ?)"
            params.extend([like, like, like, like])
        if ward != "All":
            sql += " AND ward = ?"
            params.append(int(ward.replace("Ward ", "")))
        if status != "All":
            sql += " AND status = ?"
            params.append(status)
        if department != "All":
            sql += " AND department = ?"
            params.append(department)
        sql += " ORDER BY updated_at DESC"
        rows = self.db.query_all(sql, tuple(params))
        for r in rows:
            r["photo_urls"] = json.loads(r.get("photo_urls_json") or "[]")
        return rows

    def summary(self) -> dict[str, Any]:
        rows = self.db.query_all("SELECT status, estimated_cost FROM works")
        res = {"Total": len(rows), "In Progress": 0, "Completed": 0, "Delayed": 0, "Tendering": 0, "total_cost": 0.0}
        for r in rows:
            st = r["status"]
            res[st] = res.get(st, 0) + 1
            res["total_cost"] += float(r.get("estimated_cost") or 0)
        return res

    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        wid = str(uuid.uuid4())
        now = utc_now_iso()
        cnt_row = self.db.query_one("SELECT COUNT(*) AS cnt FROM works")
        code = f"WRK-2026-{(int(cnt_row['cnt']) if cnt_row else 0) + 1:02d}"
        photo_urls = data.get("photo_urls", [])
        self.db.execute(
            """
            INSERT INTO works (
                id, work_code, title_en, title_mr, location_text, ward, department,
                contractor_name, estimated_cost, amount_spent, financial_year,
                start_date, expected_end_date, progress_percent, status, photo_urls_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                wid,
                code,
                data["title_en"],
                data.get("title_mr") or data["title_en"],
                data["location_text"],
                int(data["ward"]),
                data["department"],
                data.get("contractor_name", ""),
                float(data["estimated_cost"]),
                float(data.get("amount_spent", 0)),
                data.get("financial_year", "2026-27"),
                data["start_date"],
                data["expected_end_date"],
                int(data.get("progress_percent", 0)),
                data.get("status", "In Progress"),
                json.dumps(photo_urls),
                now,
                now,
            ),
        )
        row = self.db.query_one("SELECT * FROM works WHERE id = ?", (wid,))
        assert row is not None
        row["photo_urls"] = photo_urls
        self.db.enqueue_sync("works", wid, "UPSERT", {
            "id": wid,
            "work_code": code,
            "title_en": row["title_en"],
            "title_mr": row["title_mr"],
            "location_text": row["location_text"],
            "ward": row["ward"],
            "department": row["department"],
            "contractor_name": row["contractor_name"],
            "estimated_cost": row["estimated_cost"],
            "amount_spent": row["amount_spent"],
            "financial_year": row["financial_year"],
            "start_date": row["start_date"],
            "expected_end_date": row["expected_end_date"],
            "progress_percent": row["progress_percent"],
            "status": row["status"],
            "photo_urls": photo_urls,
            "created_at": now,
            "updated_at": now,
        })
        return row

    def update_work(self, work_id: str, data: dict[str, Any]) -> None:
        now = utc_now_iso()
        photo_urls = data.get("photo_urls", [])
        self.db.execute(
            """
            UPDATE works
            SET progress_percent = ?, status = ?, amount_spent = ?, contractor_name = ?,
                photo_urls_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                int(data["progress_percent"]),
                data["status"],
                float(data.get("amount_spent", 0)),
                data.get("contractor_name", ""),
                json.dumps(photo_urls),
                now,
                work_id,
            ),
        )
        row = self.db.query_one("SELECT * FROM works WHERE id = ?", (work_id,))
        if row:
            self.db.enqueue_sync("works", work_id, "UPSERT", {
                "id": row["id"],
                "work_code": row["work_code"],
                "title_en": row["title_en"],
                "title_mr": row["title_mr"],
                "location_text": row["location_text"],
                "ward": row["ward"],
                "department": row["department"],
                "contractor_name": row["contractor_name"],
                "estimated_cost": row["estimated_cost"],
                "amount_spent": row["amount_spent"],
                "start_date": row["start_date"],
                "expected_end_date": row["expected_end_date"],
                "progress_percent": row["progress_percent"],
                "status": row["status"],
                "photo_urls": photo_urls,
                "updated_at": now,
            })
