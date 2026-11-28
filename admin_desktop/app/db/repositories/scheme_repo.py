"""Repository for Government Schemes (Yojana) with plain-text document checklists."""

from __future__ import annotations

import json
import uuid
from typing import Any

from app.db.models import utc_now_iso
from app.db.sqlite_manager import SQLiteManager


class SchemeRepository:
    def __init__(self, db: SQLiteManager) -> None:
        self.db = db

    def list_all(self, search: str = "", active_filter: str = "All", department: str = "All") -> list[dict[str, Any]]:
        sql = "SELECT * FROM schemes WHERE 1=1"
        params: list[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            sql += " AND (name_en LIKE ? OR name_mr LIKE ? OR category LIKE ? OR department LIKE ?)"
            params.extend([like, like, like, like])
        if active_filter == "Active":
            sql += " AND is_active = 1"
        elif active_filter == "Inactive":
            sql += " AND is_active = 0"
        if department != "All":
            sql += " AND department = ?"
            params.append(department)
        sql += " ORDER BY updated_at DESC"
        rows = self.db.query_all(sql, tuple(params))
        for r in rows:
            r["required_documents_en"] = json.loads(r.get("required_documents_en_json") or "[]")
            r["required_documents_mr"] = json.loads(r.get("required_documents_mr_json") or "[]")
            r["eligibility_tags"] = json.loads(r.get("eligibility_tags_json") or "[]")
        return rows

    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        sid = str(uuid.uuid4())
        now = utc_now_iso()
        docs_en = [d.strip() for d in data.get("required_documents_en", []) if d.strip()]
        docs_mr = [d.strip() for d in data.get("required_documents_mr", docs_en) if d.strip()]
        tags = [t.strip().lower() for t in data.get("eligibility_tags", []) if t.strip()]
        self.db.execute(
            """
            INSERT INTO schemes (
                id, name_en, name_mr, category, department, description_en, description_mr,
                eligibility_en, eligibility_mr, eligibility_tags_json, benefit_amount_text,
                required_documents_en_json, required_documents_mr_json, application_url,
                applications_count, is_active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
            """,
            (
                sid,
                data["name_en"],
                data.get("name_mr") or data["name_en"],
                data["category"],
                data["department"],
                data["description_en"],
                data.get("description_mr") or data["description_en"],
                data["eligibility_en"],
                data.get("eligibility_mr") or data["eligibility_en"],
                json.dumps(tags),
                data["benefit_amount_text"],
                json.dumps(docs_en, ensure_ascii=False),
                json.dumps(docs_mr, ensure_ascii=False),
                data.get("application_url", ""),
                1 if data.get("is_active", True) else 0,
                now,
                now,
            ),
        )
        row = self.db.query_one("SELECT * FROM schemes WHERE id = ?", (sid,))
        assert row is not None
        self.db.enqueue_sync("schemes", sid, "UPSERT", {
            "id": sid,
            "name_en": row["name_en"],
            "name_mr": row["name_mr"],
            "category": row["category"],
            "department": row["department"],
            "description_en": row["description_en"],
            "description_mr": row["description_mr"],
            "eligibility_en": row["eligibility_en"],
            "eligibility_mr": row["eligibility_mr"],
            "eligibility_tags": tags,
            "benefit_amount_text": row["benefit_amount_text"],
            "required_documents_en": docs_en,
            "required_documents_mr": docs_mr,
            "is_active": bool(row["is_active"]),
            "created_at": now,
            "updated_at": now,
        })
        return row

    def toggle_active(self, scheme_id: str) -> None:
        now = utc_now_iso()
        self.db.execute(
            "UPDATE schemes SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END, updated_at = ? WHERE id = ?",
            (now, scheme_id),
        )
        row = self.db.query_one("SELECT * FROM schemes WHERE id = ?", (scheme_id,))
        if row:
            self.db.enqueue_sync("schemes", scheme_id, "UPSERT", {
                "id": row["id"],
                "name_en": row["name_en"],
                "name_mr": row["name_mr"],
                "category": row["category"],
                "department": row["department"],
                "description_en": row["description_en"],
                "description_mr": row["description_mr"],
                "eligibility_en": row["eligibility_en"],
                "eligibility_mr": row["eligibility_mr"],
                "benefit_amount_text": row["benefit_amount_text"],
                "is_active": bool(row["is_active"]),
                "updated_at": now,
            })

    def update_scheme(self, scheme_id: str, data: dict[str, Any]) -> None:
        now = utc_now_iso()
        docs_en = [d.strip() for d in data.get("required_documents_en", []) if d.strip()]
        docs_mr = [d.strip() for d in data.get("required_documents_mr", docs_en) if d.strip()]
        self.db.execute(
            """
            UPDATE schemes
            SET name_en = ?, name_mr = ?, category = ?, department = ?,
                benefit_amount_text = ?, eligibility_en = ?, eligibility_mr = ?,
                required_documents_en_json = ?, required_documents_mr_json = ?,
                description_en = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                data["name_en"],
                data.get("name_mr") or data["name_en"],
                data["category"],
                data["department"],
                data["benefit_amount_text"],
                data["eligibility_en"],
                data.get("eligibility_mr") or data["eligibility_en"],
                json.dumps(docs_en, ensure_ascii=False),
                json.dumps(docs_mr, ensure_ascii=False),
                data.get("description_en", data["eligibility_en"]),
                now,
                scheme_id,
            ),
        )
        self.db.enqueue_sync("schemes", scheme_id, "UPSERT", {
            "id": scheme_id,
            "name_en": data["name_en"],
            "name_mr": data.get("name_mr") or data["name_en"],
            "category": data["category"],
            "department": data["department"],
            "benefit_amount_text": data["benefit_amount_text"],
            "eligibility_en": data["eligibility_en"],
            "eligibility_mr": data.get("eligibility_mr") or data["eligibility_en"],
            "required_documents_en": docs_en,
            "required_documents_mr": docs_mr,
            "updated_at": now,
        })
