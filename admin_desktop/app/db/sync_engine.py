"""Offline-first background sync engine between local SQLite and Supabase."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from dataclasses import dataclass
from threading import Lock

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

    SYNCED_TABLES = (
        "complaints",
        "works",
        "schemes",
        "notices",
        "certificate_applications",
        "document_sign_requests",
        "citizen_accounts",
        "tax_assessments",
    )

    def __init__(self, db: SQLiteManager, cloud: SupabaseGateway) -> None:
        self.db = db
        self.cloud = cloud
        self._run_lock = Lock()

    def run_once(self) -> SyncStatusReport:
        """Execute one thread-safe push + parallel pull cycle without blocking UI."""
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

        with self._run_lock:
            pushed = self._push_queue()
            pulled, had_network = self._pull_cloud_updates_parallel()

            if not had_network and not pushed and not self.cloud.health_check():
                return SyncStatusReport(
                    is_online=False,
                    pushed_count=0,
                    pulled_count=0,
                    pending_count=self.db.pending_sync_count(),
                    failed_count=self.db.failed_sync_count(),
                    message="Offline — changes queued safely",
                )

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
        pulled, _ = self._pull_cloud_updates_parallel()
        return pulled

    def _pull_cloud_updates_parallel(self) -> tuple[int, bool]:
        pulled = 0
        any_network_ok = False
        since_by_table: dict[str, str] = {}
        for table in self.SYNCED_TABLES:
            meta = self.db.query_one(
                "SELECT last_pulled_at FROM sync_metadata WHERE entity_type = ?",
                (table,),
            )
            since_by_table[table] = meta["last_pulled_at"] if meta else "1970-01-01T00:00:00+00:00"

        def _fetch_table(tbl: str) -> tuple[str, list[dict] | None]:
            try:
                return tbl, self.cloud.pull_since(tbl, since_by_table[tbl])
            except Exception:
                return tbl, None

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(_fetch_table, self.SYNCED_TABLES))

        for table, cloud_rows in results:
            if cloud_rows is None:
                continue
            any_network_ok = True
            since = since_by_table[table]
            newest = since
            for row in cloud_rows:
                # LWW guard: skip overwriting if a pending local mutation exists
                pending_local = self.db.query_one(
                    "SELECT id FROM sync_queue WHERE entity_type = ? AND entity_id = ? AND status = 'pending'",
                    (table, row["id"]),
                )
                if pending_local:
                    continue
                try:
                    if table == "complaints":
                        self._upsert_local_complaint(row)
                    elif table == "certificate_applications":
                        self._upsert_local_certificate(row)
                    elif table == "document_sign_requests":
                        self._upsert_local_sign_request(row)
                    elif table == "citizen_accounts":
                        self._upsert_local_citizen(row)
                    elif table == "tax_assessments":
                        self._upsert_local_tax(row)
                    elif table == "works":
                        self._upsert_local_work_votes(row)
                    pulled += 1
                    if row.get("updated_at", "") > newest:
                        newest = row["updated_at"]
                except Exception:
                    continue

            if cloud_rows:
                self.db.execute(
                    """
                    INSERT INTO sync_metadata (entity_type, last_pulled_at)
                    VALUES (?, ?)
                    ON CONFLICT(entity_type) DO UPDATE SET last_pulled_at = excluded.last_pulled_at
                    """,
                    (table, newest or utc_now_iso()),
                )
        return pulled, any_network_ok

    def _resolve_local_id(self, table: str, cloud_id: str, unique_col: str, unique_val: str) -> str:
        existing = self.db.query_one(
            f"SELECT id FROM {table} WHERE id = ? OR UPPER({unique_col}) = UPPER(?)",
            (cloud_id, unique_val),
        )
        return str(existing["id"]) if existing else cloud_id

    def _upsert_local_complaint(self, row: dict) -> None:
        local_id = self._resolve_local_id("complaints", row["id"], "ticket_number", row["ticket_number"])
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
                local_id,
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

    def _upsert_local_certificate(self, row: dict) -> None:
        local_id = self._resolve_local_id("certificate_applications", row["id"], "application_no", row["application_no"])
        self.db.execute(
            """
            INSERT INTO certificate_applications (
                id, application_no, applicant_name, applicant_phone, ward, certificate_type,
                submitted_doc_checklist_json, uploaded_docs_json, doc_verification_notes,
                verified_by, issued_pdf_data_url, issued_qr_token, signed_at,
                status, sla_deadline, remarks, applied_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status = excluded.status,
                uploaded_docs_json = excluded.uploaded_docs_json,
                verified_by = excluded.verified_by,
                issued_pdf_data_url = excluded.issued_pdf_data_url,
                issued_qr_token = excluded.issued_qr_token,
                remarks = excluded.remarks,
                updated_at = excluded.updated_at
            """,
            (
                local_id,
                row["application_no"],
                row["applicant_name"],
                row["applicant_phone"],
                row.get("ward") or 1,
                row["certificate_type"],
                json.dumps(row.get("submitted_doc_checklist") or [], ensure_ascii=False),
                json.dumps(row.get("uploaded_docs") or [], ensure_ascii=False),
                row.get("doc_verification_notes") or "",
                row.get("verified_by") or "",
                row.get("issued_pdf_data_url") or "",
                row.get("issued_qr_token") or "",
                row.get("signed_at"),
                row.get("status") or "Pending",
                row.get("sla_deadline"),
                row.get("remarks") or "",
                row.get("applied_at") or row.get("updated_at") or utc_now_iso(),
                row.get("updated_at") or utc_now_iso(),
            ),
        )

    def _upsert_local_sign_request(self, row: dict) -> None:
        local_id = self._resolve_local_id("document_sign_requests", row["id"], "request_no", row["request_no"])
        self.db.execute(
            """
            INSERT INTO document_sign_requests (
                id, request_no, citizen_name, citizen_phone, ward, document_title,
                signatory_role, citizen_notes, original_doc_name, original_doc_data_url,
                status, signed_doc_data_url, signed_by_name, official_remarks,
                signature_hash, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status = excluded.status,
                signed_doc_data_url = excluded.signed_doc_data_url,
                signed_by_name = excluded.signed_by_name,
                official_remarks = excluded.official_remarks,
                signature_hash = excluded.signature_hash,
                updated_at = excluded.updated_at
            """,
            (
                local_id,
                row["request_no"],
                row["citizen_name"],
                row["citizen_phone"],
                row.get("ward") or 1,
                row["document_title"],
                row.get("signatory_role") or "Sarpanch",
                row.get("citizen_notes") or "",
                row.get("original_doc_name") or "",
                row.get("original_doc_data_url") or "",
                row.get("status") or "Pending",
                row.get("signed_doc_data_url") or "",
                row.get("signed_by_name") or "",
                row.get("official_remarks") or "",
                row.get("signature_hash") or "",
                row.get("created_at") or utc_now_iso(),
                row.get("updated_at") or utc_now_iso(),
            ),
        )

    def _upsert_local_citizen(self, row: dict) -> None:
        local_id = self._resolve_local_id("citizen_accounts", row["id"], "voter_id", row["voter_id"])
        self.db.execute(
            """
            INSERT INTO citizen_accounts (
                id, full_name, voter_id, password_hash, phone, ward, photo_data_url,
                approval_status, rejection_reason, reviewed_by, reviewed_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                approval_status = excluded.approval_status,
                rejection_reason = excluded.rejection_reason,
                reviewed_by = excluded.reviewed_by,
                updated_at = excluded.updated_at
            """,
            (
                local_id,
                row["full_name"],
                row["voter_id"],
                row.get("password_hash") or "",
                row.get("phone") or "",
                row.get("ward") or 1,
                row.get("photo_data_url") or "",
                row.get("approval_status") or "Pending",
                row.get("rejection_reason") or "",
                row.get("reviewed_by") or "",
                row.get("reviewed_at"),
                row.get("created_at") or utc_now_iso(),
                row.get("updated_at") or utc_now_iso(),
            ),
        )

    def _upsert_local_tax(self, row: dict) -> None:
        local_id = self._resolve_local_id("tax_assessments", row["id"], "property_no", row["property_no"])
        self.db.execute(
            """
            INSERT INTO tax_assessments (
                id, property_no, owner_name, owner_phone, ward, house_tax, water_tax,
                paid_amount, utr_ref, receipt_no, receipt_pdf_data_url, status,
                financial_year, paid_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                paid_amount = excluded.paid_amount,
                utr_ref = excluded.utr_ref,
                receipt_no = excluded.receipt_no,
                receipt_pdf_data_url = excluded.receipt_pdf_data_url,
                status = excluded.status,
                paid_at = excluded.paid_at,
                updated_at = excluded.updated_at
            """,
            (
                local_id,
                row["property_no"],
                row["owner_name"],
                row.get("owner_phone") or "",
                row.get("ward") or 1,
                float(row.get("house_tax") or 0),
                float(row.get("water_tax") or 0),
                float(row.get("paid_amount") or 0),
                row.get("utr_ref") or "",
                row.get("receipt_no") or "",
                row.get("receipt_pdf_data_url") or "",
                row.get("status") or "Unpaid",
                row.get("financial_year") or "2026-27",
                row.get("paid_at"),
                row.get("created_at") or utc_now_iso(),
                row.get("updated_at") or utc_now_iso(),
            ),
        )

    def _upsert_local_work_votes(self, row: dict) -> None:
        self.db.execute(
            """
            UPDATE works
            SET verified_votes = ?, flagged_votes = ?, updated_at = ?
            WHERE id = ? OR UPPER(work_code) = UPPER(?)
            """,
            (
                int(row.get("verified_votes") or 0),
                int(row.get("flagged_votes") or 0),
                row.get("updated_at") or utc_now_iso(),
                row["id"],
                row.get("work_code") or "",
            ),
        )
