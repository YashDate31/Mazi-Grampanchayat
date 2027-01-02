"""Offline-first bidirectional background sync engine between local SQLite and Supabase."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from dataclasses import dataclass
from threading import Lock
from typing import Any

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
    """Processes sync_queue FIFO, bootstraps empty cloud tables, and pulls cloud deltas."""

    SYNCED_TABLES = (
        "village_profile",
        "utility_status",
        "emergency_services",
        "works",
        "schemes",
        "notices",
        "complaints",
        "certificate_applications",
        "document_sign_requests",
        "citizen_accounts",
        "tax_assessments",
        "financial_transactions",
        "waste_schedules",
        "gram_sabha_meetings",
    )

    def __init__(self, db: SQLiteManager, cloud: SupabaseGateway) -> None:
        self.db = db
        self.cloud = cloud
        self._run_lock = Lock()
        self._bootstrapped = False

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
            if not self._bootstrapped:
                pushed += self._bootstrap_cloud_from_local_if_empty()
                self._bootstrapped = True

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

    @staticmethod
    def _cloud_urls_only(items: list[str]) -> list[str]:
        return [u for u in items if str(u).startswith(("http://", "https://", "data:"))]

    def _bootstrap_cloud_from_local_if_empty(self) -> int:
        """Ensure a fresh Supabase project receives Admin's baseline village tables automatically."""
        pushed = 0
        try:
            if not self.cloud.health_check():
                return 0
        except Exception:
            return 0

        def _sync_if_empty(table: str, rows: list[dict[str, Any]]) -> None:
            nonlocal pushed
            if not rows or not self.cloud.table_is_empty(table):
                return
            for r in rows:
                try:
                    self.cloud.upsert_row(table, r)
                    pushed += 1
                except Exception:
                    continue

        vp = self.db.query_all("SELECT * FROM village_profile LIMIT 1")
        _sync_if_empty("village_profile", vp)

        utl = self.db.query_all("SELECT * FROM utility_status")
        _sync_if_empty("utility_status", utl)

        emg = self.db.query_all("SELECT * FROM emergency_services")
        for r in emg:
            r["is_active"] = bool(r.get("is_active", 1))
        _sync_if_empty("emergency_services", emg)

        tax = self.db.query_all("SELECT * FROM tax_assessments")
        _sync_if_empty("tax_assessments", tax)

        fin = self.db.query_all(
            "SELECT id,financial_year,tx_type,category,title,title_mr,amount,tx_date,reference_no,created_at,updated_at FROM financial_transactions"
        )
        _sync_if_empty("financial_transactions", fin)

        wst = self.db.query_all("SELECT * FROM waste_schedules")
        _sync_if_empty("waste_schedules", wst)

        sab = self.db.query_all("SELECT * FROM gram_sabha_meetings")
        for r in sab:
            r["agenda_items"] = json.loads(r.pop("agenda_items_json", "[]") or "[]")
            r["is_past"] = bool(r.get("is_past", 0))
        _sync_if_empty("gram_sabha_meetings", sab)

        ntc = self.db.query_all("SELECT * FROM notices")
        for r in ntc:
            r["is_urgent"] = bool(r.get("is_urgent", 0))
        _sync_if_empty("notices", ntc)

        wrk = self.db.query_all("SELECT * FROM works")
        for r in wrk:
            r["photo_urls"] = self._cloud_urls_only(json.loads(r.pop("photo_urls_json", "[]") or "[]"))
        _sync_if_empty("works", wrk)

        sch = self.db.query_all("SELECT * FROM schemes")
        for r in sch:
            r["eligibility_tags"] = json.loads(r.pop("eligibility_tags_json", "[]") or "[]")
            r["required_documents_en"] = json.loads(r.pop("required_documents_en_json", "[]") or "[]")
            r["required_documents_mr"] = json.loads(r.pop("required_documents_mr_json", "[]") or "[]")
            r["is_active"] = bool(r.get("is_active", 1))
        _sync_if_empty("schemes", sch)

        return pushed

    def _push_queue(self) -> int:
        # Recover legacy conflict/null/timeout failed rows cleanly
        self.db.execute(
            """
            UPDATE sync_queue
            SET status = 'pending', retry_count = 0
            WHERE status = 'failed'
              AND (last_error LIKE '%23505%' OR last_error LIKE '%57014%' OR last_error LIKE '%23502%')
            """
        )
        rows = self.db.query_all(
            "SELECT * FROM sync_queue WHERE status = 'pending' ORDER BY id ASC LIMIT 50"
        )
        pushed = 0
        for item in rows:
            try:
                payload = json.loads(item["payload_json"])
                if item["entity_type"] == "schemes":
                    payload["description_en"] = (
                        payload.get("description_en")
                        or payload.get("eligibility_en")
                        or payload.get("name_en")
                        or ""
                    )
                    payload["description_mr"] = (
                        payload.get("description_mr")
                        or payload.get("eligibility_mr")
                        or payload["description_en"]
                    )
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
                new_status = "failed" if retries >= 8 else "pending"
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
            since = meta["last_pulled_at"] if meta else "1970-01-01T00:00:00+00:00"
            since_by_table[table] = since

        def _fetch_table(tbl: str) -> tuple[str, list[dict] | None]:
            try:
                return tbl, self.cloud.pull_since(tbl, since_by_table[tbl])
            except Exception:
                return tbl, None

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(_fetch_table, self.SYNCED_TABLES))

        handlers = {
            "village_profile": self._upsert_local_village,
            "utility_status": self._upsert_local_utility,
            "emergency_services": self._upsert_local_emergency,
            "works": self._upsert_local_work,
            "schemes": self._upsert_local_scheme,
            "notices": self._upsert_local_notice,
            "complaints": self._upsert_local_complaint,
            "certificate_applications": self._upsert_local_certificate,
            "document_sign_requests": self._upsert_local_sign_request,
            "citizen_accounts": self._upsert_local_citizen,
            "tax_assessments": self._upsert_local_tax,
            "financial_transactions": self._upsert_local_finance,
            "waste_schedules": self._upsert_local_waste,
            "gram_sabha_meetings": self._upsert_local_sabha,
        }

        for table, cloud_rows in results:
            if cloud_rows is None:
                continue
            any_network_ok = True
            since = since_by_table[table]
            newest = since
            handler = handlers.get(table)
            if not handler:
                continue
            for row in cloud_rows:
                pending_local = self.db.query_one(
                    "SELECT id FROM sync_queue WHERE entity_type = ? AND entity_id = ? AND status = 'pending'",
                    (table, row["id"]),
                )
                if pending_local:
                    continue
                try:
                    handler(row)
                    pulled += 1
                    row_ts = str(row.get("updated_at") or "")
                    if row_ts > newest:
                        newest = row_ts
                except Exception:
                    continue

            if cloud_rows and newest:
                self.db.execute(
                    """
                    INSERT INTO sync_metadata (entity_type, last_pulled_at)
                    VALUES (?, ?)
                    ON CONFLICT(entity_type) DO UPDATE SET last_pulled_at = excluded.last_pulled_at
                    """,
                    (table, newest),
                )
        return pulled, any_network_ok

    def _resolve_local_id(self, table: str, cloud_id: str, unique_col: str, unique_val: str) -> str:
        existing = self.db.query_one(
            f"SELECT id FROM {table} WHERE id = ? OR UPPER({unique_col}) = UPPER(?)",
            (cloud_id, unique_val),
        )
        return str(existing["id"]) if existing else cloud_id

    def _upsert_local_village(self, row: dict) -> None:
        existing = self.db.query_one("SELECT id FROM village_profile LIMIT 1")
        local_id = str(existing["id"]) if existing else row["id"]
        self.db.execute(
            """
            INSERT INTO village_profile (
                id, village_name_en, village_name_mr, taluka_en, taluka_mr,
                district_en, district_mr, pincode, total_wards, helpline_phone, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                village_name_en = excluded.village_name_en,
                village_name_mr = excluded.village_name_mr,
                taluka_en = excluded.taluka_en,
                district_en = excluded.district_en,
                helpline_phone = excluded.helpline_phone,
                updated_at = excluded.updated_at
            """,
            (
                local_id,
                row["village_name_en"],
                row["village_name_mr"],
                row["taluka_en"],
                row["taluka_mr"],
                row["district_en"],
                row["district_mr"],
                row.get("pincode") or "412405",
                int(row.get("total_wards") or 6),
                row.get("helpline_phone") or "",
                row.get("updated_at") or utc_now_iso(),
            ),
        )

    def _upsert_local_utility(self, row: dict) -> None:
        self.db.execute(
            """
            INSERT INTO utility_status (id, label_en, label_mr, status, detail_en, detail_mr, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status = excluded.status,
                detail_en = excluded.detail_en,
                detail_mr = excluded.detail_mr,
                updated_at = excluded.updated_at
            """,
            (
                row["id"],
                row["label_en"],
                row["label_mr"],
                row["status"],
                row.get("detail_en") or "",
                row.get("detail_mr") or "",
                row.get("updated_at") or utc_now_iso(),
            ),
        )

    def _upsert_local_emergency(self, row: dict) -> None:
        self.db.execute(
            """
            INSERT INTO emergency_services (
                id, name_en, name_mr, category, contact_number, secondary_number,
                address, ward, availability, notes, is_active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name_en = excluded.name_en,
                name_mr = excluded.name_mr,
                category = excluded.category,
                contact_number = excluded.contact_number,
                is_active = excluded.is_active,
                updated_at = excluded.updated_at
            """,
            (
                row["id"],
                row["name_en"],
                row["name_mr"],
                row["category"],
                row["contact_number"],
                row.get("secondary_number") or "",
                row.get("address") or "",
                int(row.get("ward") or 0),
                row.get("availability") or "24x7",
                row.get("notes") or "",
                1 if row.get("is_active", True) else 0,
                row.get("created_at") or utc_now_iso(),
                row.get("updated_at") or utc_now_iso(),
            ),
        )

    def _upsert_local_work(self, row: dict) -> None:
        local_id = self._resolve_local_id("works", row["id"], "work_code", row["work_code"])
        self.db.execute(
            """
            INSERT INTO works (
                id, work_code, title_en, title_mr, location_text, ward, department,
                contractor_name, estimated_cost, amount_spent, financial_year,
                start_date, expected_end_date, progress_percent, status,
                photo_urls_json, verified_votes, flagged_votes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                progress_percent = excluded.progress_percent,
                amount_spent = excluded.amount_spent,
                status = excluded.status,
                verified_votes = excluded.verified_votes,
                flagged_votes = excluded.flagged_votes,
                updated_at = excluded.updated_at
            """,
            (
                local_id,
                row["work_code"],
                row["title_en"],
                row.get("title_mr") or row["title_en"],
                row["location_text"],
                int(row.get("ward") or 1),
                row["department"],
                row.get("contractor_name") or "",
                float(row.get("estimated_cost") or 0),
                float(row.get("amount_spent") or 0),
                row.get("financial_year") or "2026-27",
                str(row.get("start_date") or "2026-01-01")[:10],
                str(row.get("expected_end_date") or "2026-12-31")[:10],
                int(row.get("progress_percent") or 0),
                row.get("status") or "In Progress",
                json.dumps(row.get("photo_urls") or [], ensure_ascii=False),
                int(row.get("verified_votes") or 0),
                int(row.get("flagged_votes") or 0),
                row.get("created_at") or utc_now_iso(),
                row.get("updated_at") or utc_now_iso(),
            ),
        )

    def _upsert_local_scheme(self, row: dict) -> None:
        self.db.execute(
            """
            INSERT INTO schemes (
                id, name_en, name_mr, category, department, description_en, description_mr,
                eligibility_en, eligibility_mr, eligibility_tags_json, benefit_amount_text,
                required_documents_en_json, required_documents_mr_json, application_url,
                applications_count, is_active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name_en = excluded.name_en,
                name_mr = excluded.name_mr,
                benefit_amount_text = excluded.benefit_amount_text,
                is_active = excluded.is_active,
                updated_at = excluded.updated_at
            """,
            (
                row["id"],
                row["name_en"],
                row.get("name_mr") or row["name_en"],
                row["category"],
                row["department"],
                row.get("description_en") or "",
                row.get("description_mr") or "",
                row.get("eligibility_en") or "",
                row.get("eligibility_mr") or "",
                json.dumps(row.get("eligibility_tags") or [], ensure_ascii=False),
                row.get("benefit_amount_text") or "",
                json.dumps(row.get("required_documents_en") or [], ensure_ascii=False),
                json.dumps(row.get("required_documents_mr") or [], ensure_ascii=False),
                row.get("application_url") or "",
                int(row.get("applications_count") or 0),
                1 if row.get("is_active", True) else 0,
                row.get("created_at") or utc_now_iso(),
                row.get("updated_at") or utc_now_iso(),
            ),
        )

    def _upsert_local_notice(self, row: dict) -> None:
        self.db.execute(
            """
            INSERT INTO notices (
                id, title_en, title_mr, body_en, body_mr, sms_text_mr, sms_text_en,
                category, target_audience, channel, status, is_urgent, sent_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title_en = excluded.title_en,
                title_mr = excluded.title_mr,
                status = excluded.status,
                updated_at = excluded.updated_at
            """,
            (
                row["id"],
                row["title_en"],
                row.get("title_mr") or row["title_en"],
                row.get("body_en") or "",
                row.get("body_mr") or "",
                row.get("sms_text_mr") or "",
                row.get("sms_text_en") or "",
                row.get("category") or "General",
                row.get("target_audience") or "All Villagers",
                row.get("channel") or "Both",
                row.get("status") or "Sent",
                1 if row.get("is_urgent") else 0,
                row.get("sent_at"),
                row.get("created_at") or utc_now_iso(),
                row.get("updated_at") or utc_now_iso(),
            ),
        )

    def _upsert_local_complaint(self, row: dict) -> None:
        local_id = self._resolve_local_id("complaints", row["id"], "ticket_number", row["ticket_number"])
        self.db.execute(
            """
            INSERT INTO complaints (
                id, ticket_number, citizen_name, citizen_phone, citizen_preferred_lang,
                ward, location_text, category, title, title_mr, description, description_mr,
                photo_urls_json, after_photo_urls_json, citizen_verified, priority, status,
                assigned_department, sla_deadline, resolved_at, resolution_notes,
                citizen_rating, citizen_feedback, ai_summary_en, ai_summary_mr, ai_reasoning,
                is_ai_triaged, source_channel, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status = excluded.status,
                priority = excluded.priority,
                assigned_department = excluded.assigned_department,
                citizen_verified = excluded.citizen_verified,
                citizen_rating = excluded.citizen_rating,
                citizen_feedback = excluded.citizen_feedback,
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
                json.dumps(row.get("after_photo_urls", []), ensure_ascii=False),
                1 if row.get("citizen_verified") is True else (0 if row.get("citizen_verified") is False else None),
                row.get("priority", "Medium"),
                row.get("status", "Pending"),
                row.get("assigned_department", ""),
                row.get("sla_deadline") or utc_now_iso(),
                row.get("resolved_at"),
                row.get("resolution_notes", ""),
                row.get("citizen_rating"),
                row.get("citizen_feedback") or "",
                row.get("ai_summary_en", ""),
                row.get("ai_summary_mr", ""),
                row.get("ai_reasoning", ""),
                1 if row.get("is_ai_triaged") else 0,
                row.get("source_channel", "web"),
                row.get("created_at") or utc_now_iso(),
                row.get("updated_at") or utc_now_iso(),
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

    def _upsert_local_finance(self, row: dict) -> None:
        self.db.execute(
            """
            INSERT INTO financial_transactions (
                id, financial_year, tx_type, category, title, title_mr, amount,
                tx_date, reference_no, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                amount = excluded.amount,
                title = excluded.title,
                updated_at = excluded.updated_at
            """,
            (
                row["id"],
                row.get("financial_year") or "2026-27",
                row["tx_type"],
                row["category"],
                row["title"],
                row.get("title_mr") or "",
                float(row.get("amount") or 0),
                str(row.get("tx_date") or "2026-01-01")[:10],
                row.get("reference_no") or "",
                row.get("created_at") or utc_now_iso(),
                row.get("updated_at") or utc_now_iso(),
            ),
        )

    def _upsert_local_waste(self, row: dict) -> None:
        self.db.execute(
            """
            INSERT INTO waste_schedules (
                id, ward, area_name, collection_time, assigned_worker,
                vehicle_number, status, schedule_date, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status = excluded.status,
                assigned_worker = excluded.assigned_worker,
                updated_at = excluded.updated_at
            """,
            (
                row["id"],
                int(row.get("ward") or 1),
                row["area_name"],
                row["collection_time"],
                row["assigned_worker"],
                row.get("vehicle_number") or "",
                row.get("status") or "Pending",
                str(row.get("schedule_date") or "2026-01-01")[:10],
                row.get("updated_at") or utc_now_iso(),
            ),
        )

    def _upsert_local_sabha(self, row: dict) -> None:
        self.db.execute(
            """
            INSERT INTO gram_sabha_meetings (
                id, title_en, title_mr, meeting_type, meeting_date, venue,
                agenda_items_json, resolutions_summary, attendance_count, is_past,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                resolutions_summary = excluded.resolutions_summary,
                attendance_count = excluded.attendance_count,
                is_past = excluded.is_past,
                updated_at = excluded.updated_at
            """,
            (
                row["id"],
                row["title_en"],
                row.get("title_mr") or row["title_en"],
                row.get("meeting_type") or "Gram Sabha",
                row["meeting_date"],
                row.get("venue") or "Gram Panchayat Hall",
                json.dumps(row.get("agenda_items") or [], ensure_ascii=False),
                row.get("resolutions_summary") or "",
                int(row.get("attendance_count") or 0),
                1 if row.get("is_past") else 0,
                row.get("created_at") or utc_now_iso(),
                row.get("updated_at") or utc_now_iso(),
            ),
        )
