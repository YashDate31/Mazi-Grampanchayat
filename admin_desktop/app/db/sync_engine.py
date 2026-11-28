"""Offline-first background sync engine between local SQLite and Supabase."""

from __future__ import annotations

import json
from dataclasses import dataclass

from app.db.models import utc_now_iso
from app.db.sqlite_manager import SQLiteManager
from app.db.supabase_client import SupabaseGateway


@dataclass
class SyncStatusReport:
    is_online: bool
    pushed_count: int
    pulled_count: int
    pending_count: int
    failed_count: int
    message: str


class SyncEngine:
    """Processes sync_queue FIFO and pulls cloud deltas using LWW timestamps."""

    SYNCED_TABLES = ("complaints", "works", "schemes", "notices")

    def __init__(self, db: SQLiteManager, cloud: SupabaseGateway) -> None:
        self.db = db
        self.cloud = cloud

    def run_once(self) -> SyncStatusReport:
        """Execute one push + pull cycle safely."""
        pending = self.db.pending_sync_count()
        failed = self.db.failed_sync_count()

        if not self.cloud.is_configured:
            return SyncStatusReport(
                is_online=False,
                pushed_count=0,
                pulled_count=0,
                pending_count=pending,
                failed_count=failed,
                message="Offline Demo Mode (local SQLite)",
            )

        if not self.cloud.health_check():
            return SyncStatusReport(
                is_online=False,
                pushed_count=0,
                pulled_count=0,
                pending_count=pending,
                failed_count=failed,
                message="Offline — changes queued safely",
            )

        pushed = self._push_queue()
        pulled = self._pull_cloud_updates()

        return SyncStatusReport(
            is_online=True,
            pushed_count=pushed,
            pulled_count=pulled,
            pending_count=self.db.pending_sync_count(),
            failed_count=self.db.failed_sync_count(),
            message=f"Online • Synced ({pushed}↑ / {pulled}↓)",
        )

    def _push_queue(self) -> int:
        rows = self.db.query_all(
            "SELECT * FROM sync_queue WHERE status = 'pending' ORDER BY id ASC LIMIT 50"
        )
        pushed = 0
        for item in rows:
            try:
                payload = json.loads(item["payload_json"])
                if item["operation"] == "INSERT":
                    self.cloud.insert_row(item["entity_type"], payload)
                elif item["operation"] == "DELETE":
                    self.cloud.delete_row(item["entity_type"], item["entity_id"])
                else:
                    self.cloud.upsert_row(item["entity_type"], payload)
                self.db.execute(
                    "UPDATE sync_queue SET status = 'synced', last_error = '' WHERE id = ?",
                    (item["id"],),
                )
                pushed += 1
            except Exception as exc:
                retries = int(item["retry_count"]) + 1
                new_status = "failed" if retries >= 5 else "pending"
                self.db.execute(
                    "UPDATE sync_queue SET retry_count = ?, status = ?, last_error = ? WHERE id = ?",
                    (retries, new_status, str(exc)[:400], item["id"]),
                )
        return pushed

    def _pull_cloud_updates(self) -> int:
        pulled = 0
        for table in self.SYNCED_TABLES:
            meta = self.db.query_one(
                "SELECT last_pulled_at FROM sync_metadata WHERE entity_type = ?",
                (table,),
            )
            since = meta["last_pulled_at"] if meta else "1970-01-01T00:00:00+00:00"
            try:
                cloud_rows = self.cloud.pull_since(table, since)
            except Exception:
                continue

            newest = since
            for row in cloud_rows:
                # LWW guard: skip overwriting if a pending local mutation exists
                pending_local = self.db.query_one(
                    "SELECT id FROM sync_queue WHERE entity_type = ? AND entity_id = ? AND status = 'pending'",
                    (table, row["id"]),
                )
                if pending_local:
                    continue
                if table == "complaints":
                    self._upsert_local_complaint(row)
                pulled += 1
                if row.get("updated_at", "") > newest:
                    newest = row["updated_at"]

            if cloud_rows:
                self.db.execute(
                    """
                    INSERT INTO sync_metadata (entity_type, last_pulled_at)
                    VALUES (?, ?)
                    ON CONFLICT(entity_type) DO UPDATE SET last_pulled_at = excluded.last_pulled_at
                    """,
                    (table, newest or utc_now_iso()),
                )
        return pulled

    def _upsert_local_complaint(self, row: dict) -> None:
        self.db.execute(
            """
            INSERT INTO complaints (
                id, ticket_number, citizen_name, citizen_phone, citizen_preferred_lang,
                ward, location_text, category, title, title_mr, description, description_mr,
                photo_urls_json, priority, status, assigned_department, sla_deadline,
                resolved_at, resolution_notes, ai_summary_en, ai_summary_mr, ai_reasoning,
                is_ai_triaged, source_channel, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status = excluded.status,
                priority = excluded.priority,
                assigned_department = excluded.assigned_department,
                resolved_at = excluded.resolved_at,
                resolution_notes = excluded.resolution_notes,
                updated_at = excluded.updated_at
            """,
            (
                row["id"],
                row["ticket_number"],
                row["citizen_name"],
                row["citizen_phone"],
                row.get("citizen_preferred_lang", "mr"),
                row["ward"],
                row["location_text"],
                row["category"],
                row["title"],
                row.get("title_mr", ""),
                row["description"],
                row.get("description_mr", ""),
                json.dumps(row.get("photo_urls", []), ensure_ascii=False),
                row.get("priority", "Medium"),
                row.get("status", "Pending"),
                row.get("assigned_department", ""),
                row["sla_deadline"],
                row.get("resolved_at"),
                row.get("resolution_notes", ""),
                row.get("ai_summary_en", ""),
                row.get("ai_summary_mr", ""),
                row.get("ai_reasoning", ""),
                1 if row.get("is_ai_triaged") else 0,
                row.get("source_channel", "web"),
                row["created_at"],
                row["updated_at"],
            ),
        )
