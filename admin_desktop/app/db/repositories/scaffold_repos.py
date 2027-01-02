"""Repositories for Certificates, Finance, Waste, Gram Sabha, Users, Village & SMS logs."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from app.db.models import utc_now_iso
from app.db.sqlite_manager import SQLiteManager


class ScaffoldRepositories:
    def __init__(self, db: SQLiteManager) -> None:
        self.db = db

    # --- Village Profile ---
    def get_village_profile(self) -> dict[str, Any]:
        row = self.db.query_one("SELECT * FROM village_profile LIMIT 1")
        return row or {
            "village_name_en": "Awasari Khurd",
            "village_name_mr": "अवसरी खुर्द",
            "taluka_en": "Ambegaon",
            "taluka_mr": "आंबेगाव",
            "district_en": "Pune",
            "district_mr": "पुणे",
            "total_wards": 6,
        }

    def update_village_profile(self, name_en: str, name_mr: str, taluka_en: str, district_en: str) -> None:
        self.db.execute(
            """
            UPDATE village_profile
            SET village_name_en = ?, village_name_mr = ?, taluka_en = ?, district_en = ?, updated_at = ?
            """,
            (name_en, name_mr, taluka_en, district_en, utc_now_iso()),
        )
        vp = self.db.query_one("SELECT * FROM village_profile LIMIT 1")
        if vp:
            self.db.enqueue_sync("village_profile", vp["id"], "UPSERT", dict(vp))

    # --- Certificate Applications ---
    def list_certificates(self, search: str = "", status: str = "All") -> list[dict[str, Any]]:
        sql = "SELECT * FROM certificate_applications WHERE 1=1"
        params: list[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            sql += " AND (application_no LIKE ? OR applicant_name LIKE ? OR certificate_type LIKE ?)"
            params.extend([like, like, like])
        if status != "All":
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY applied_at DESC"
        rows = self.db.query_all(sql, tuple(params))
        for r in rows:
            r["docs"] = json.loads(r.get("submitted_doc_checklist_json") or "[]")
            r["uploaded_docs"] = json.loads(r.get("uploaded_docs_json") or "[]")
        return rows

    def create_certificate(self, data: dict[str, Any]) -> dict[str, Any]:
        cid = str(uuid.uuid4())
        now = utc_now_iso()
        cnt = self.db.query_one("SELECT COUNT(*) AS cnt FROM certificate_applications")
        seq = (int(cnt["cnt"]) if cnt else 0) + 50
        prefix = "".join(w[0] for w in data["certificate_type"].split()[:2] if w and w[0].isalnum()).upper() or "CERT"
        app_no = f"{prefix}{datetime.now().year}-{seq:03d}"
        sla = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
        docs = [d.strip() for d in data.get("docs", []) if d.strip()]
        uploaded_docs = data.get("uploaded_docs") or []
        self.db.execute(
            """
            INSERT INTO certificate_applications (
                id, application_no, applicant_name, applicant_phone, ward,
                certificate_type, submitted_doc_checklist_json, uploaded_docs_json,
                status, sla_deadline, remarks, applied_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?, ?)
            """,
            (
                cid,
                app_no,
                data["applicant_name"],
                data["applicant_phone"],
                int(data.get("ward", 1)),
                data["certificate_type"],
                json.dumps(docs, ensure_ascii=False),
                json.dumps(uploaded_docs, ensure_ascii=False),
                sla,
                data.get("remarks", "Submitted via Villager Web / Counter"),
                now,
                now,
            ),
        )
        row = self.db.query_one("SELECT * FROM certificate_applications WHERE id = ?", (cid,))
        assert row is not None
        row["docs"] = docs
        row["uploaded_docs"] = uploaded_docs
        self.db.enqueue_sync("certificate_applications", cid, "UPSERT", {
            "id": cid,
            "application_no": app_no,
            "applicant_name": row["applicant_name"],
            "applicant_phone": row["applicant_phone"],
            "ward": row["ward"],
            "certificate_type": row["certificate_type"],
            "submitted_doc_checklist": docs,
            "status": "Pending",
            "sla_deadline": sla,
            "remarks": row["remarks"],
            "applied_at": now,
            "updated_at": now,
        })
        return row

    def get_certificate_by_id(self, cert_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM certificate_applications WHERE id = ?", (cert_id,))
        if not row:
            return None
        row["docs"] = json.loads(row.get("submitted_doc_checklist_json") or "[]")
        row["uploaded_docs"] = json.loads(row.get("uploaded_docs_json") or "[]")
        return row

    def verify_and_issue_certificate(
        self,
        cert_id: str,
        status: str,
        uploaded_docs: list[dict[str, Any]] | None = None,
        remarks: str = "",
        verified_by: str = "",
        issued_pdf_data_url: str = "",
        issued_qr_token: str = "",
    ) -> dict[str, Any] | None:
        now = utc_now_iso()
        signed_at = now if status == "Approved" else None
        docs_json = json.dumps(uploaded_docs, ensure_ascii=False) if uploaded_docs is not None else None
        self.db.execute(
            """
            UPDATE certificate_applications
            SET status = ?,
                uploaded_docs_json = COALESCE(?, uploaded_docs_json),
                doc_verification_notes = COALESCE(NULLIF(?, ''), doc_verification_notes),
                verified_by = COALESCE(NULLIF(?, ''), verified_by),
                issued_pdf_data_url = COALESCE(NULLIF(?, ''), issued_pdf_data_url),
                issued_qr_token = COALESCE(NULLIF(?, ''), issued_qr_token),
                signed_at = COALESCE(?, signed_at),
                remarks = COALESCE(NULLIF(?, ''), remarks),
                updated_at = ?
            WHERE id = ?
            """,
            (
                status,
                docs_json,
                remarks,
                verified_by,
                issued_pdf_data_url,
                issued_qr_token,
                signed_at,
                remarks,
                now,
                cert_id,
            ),
        )
        row = self.get_certificate_by_id(cert_id)
        if row:
            self.db.enqueue_sync("certificate_applications", cert_id, "UPSERT", {
                "id": cert_id,
                "application_no": row["application_no"],
                "applicant_name": row["applicant_name"],
                "applicant_phone": row["applicant_phone"],
                "ward": row["ward"],
                "certificate_type": row["certificate_type"],
                "submitted_doc_checklist": row.get("docs", []),
                "uploaded_docs": row.get("uploaded_docs", []),
                "doc_verification_notes": row.get("doc_verification_notes", ""),
                "verified_by": row.get("verified_by", ""),
                "issued_pdf_data_url": row.get("issued_pdf_data_url", ""),
                "issued_qr_token": row.get("issued_qr_token", ""),
                "signed_at": row.get("signed_at"),
                "status": row["status"],
                "remarks": row.get("remarks", ""),
                "updated_at": row["updated_at"],
            })
        return row

    def update_certificate_status(self, cert_id: str, status: str, remarks: str = "") -> dict[str, Any] | None:
        return self.verify_and_issue_certificate(cert_id, status, remarks=remarks)

    # --- Financial Management ---
    def list_finance(self, tx_type: str = "All", financial_year: str = "All") -> list[dict[str, Any]]:
        sql = "SELECT * FROM financial_transactions WHERE 1=1"
        params: list[Any] = []
        if tx_type != "All":
            sql += " AND tx_type = ?"
            params.append(tx_type.lower())
        if financial_year != "All":
            sql += " AND financial_year = ?"
            params.append(financial_year)
        sql += " ORDER BY tx_date DESC"
        return self.db.query_all(sql, tuple(params))

    def create_finance_tx(self, data: dict[str, Any]) -> dict[str, Any]:
        fid = str(uuid.uuid4())
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO financial_transactions (
                id, financial_year, tx_type, category, title, title_mr, amount,
                tx_date, reference_no, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fid,
                data.get("financial_year", "2026-27"),
                data["tx_type"],
                data["category"],
                data["title"],
                data.get("title_mr", data["title"]),
                float(data["amount"]),
                data["tx_date"],
                data.get("reference_no", ""),
                now,
                now,
            ),
        )
        row = self.db.query_one("SELECT * FROM financial_transactions WHERE id = ?", (fid,))
        assert row is not None
        self.db.enqueue_sync("financial_transactions", fid, "UPSERT", {
            "id": fid,
            "financial_year": row["financial_year"],
            "tx_type": row["tx_type"],
            "category": row["category"],
            "title": row["title"],
            "title_mr": row["title_mr"],
            "amount": row["amount"],
            "tx_date": row["tx_date"],
            "reference_no": row["reference_no"],
            "created_at": now,
            "updated_at": now,
        })
        return row

    # --- Waste Management ---
    def list_waste_schedules(self) -> list[dict[str, Any]]:
        return self.db.query_all("SELECT * FROM waste_schedules ORDER BY ward ASC")

    def create_waste_schedule(self, data: dict[str, Any]) -> dict[str, Any]:
        wid = str(uuid.uuid4())
        now = utc_now_iso()
        sdate = datetime.now().strftime("%Y-%m-%d")
        self.db.execute(
            """
            INSERT INTO waste_schedules (
                id, ward, area_name, collection_time, assigned_worker, vehicle_number, status, schedule_date, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?, ?)
            """,
            (wid, int(data["ward"]), data["area_name"], data["collection_time"], data["assigned_worker"], data.get("vehicle_number", ""), sdate, now),
        )
        row = self.db.query_one("SELECT * FROM waste_schedules WHERE id = ?", (wid,))
        assert row is not None
        self.db.enqueue_sync("waste_schedules", wid, "UPSERT", {
            "id": wid,
            "ward": row["ward"],
            "area_name": row["area_name"],
            "collection_time": row["collection_time"],
            "assigned_worker": row["assigned_worker"],
            "vehicle_number": row["vehicle_number"],
            "status": row["status"],
            "schedule_date": sdate,
            "updated_at": now,
        })
        return row

    def toggle_waste_status(self, waste_id: str, status: str) -> None:
        now = utc_now_iso()
        self.db.execute(
            "UPDATE waste_schedules SET status = ?, updated_at = ? WHERE id = ?",
            (status, now, waste_id),
        )
        row = self.db.query_one("SELECT * FROM waste_schedules WHERE id = ?", (waste_id,))
        if row:
            self.db.enqueue_sync("waste_schedules", waste_id, "UPSERT", {
                "id": waste_id,
                "ward": row["ward"],
                "area_name": row["area_name"],
                "collection_time": row["collection_time"],
                "assigned_worker": row["assigned_worker"],
                "vehicle_number": row["vehicle_number"],
                "status": status,
                "schedule_date": row["schedule_date"],
                "updated_at": now,
            })

    # --- Gram Sabha & Meetings ---
    def list_gram_sabha(self, is_past: int | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM gram_sabha_meetings WHERE 1=1"
        params: list[Any] = []
        if is_past is not None:
            sql += " AND is_past = ?"
            params.append(is_past)
        sql += " ORDER BY meeting_date DESC"
        rows = self.db.query_all(sql, tuple(params))
        for r in rows:
            r["agenda"] = json.loads(r.get("agenda_items_json") or "[]")
        return rows

    def create_gram_sabha(self, data: dict[str, Any]) -> dict[str, Any]:
        gid = str(uuid.uuid4())
        now = utc_now_iso()
        agenda = [a.strip() for a in data.get("agenda", []) if a.strip()]
        self.db.execute(
            """
            INSERT INTO gram_sabha_meetings (
                id, title_en, title_mr, meeting_type, meeting_date, venue,
                agenda_items_json, resolutions_summary, attendance_count, is_past,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, '', 0, 0, ?, ?)
            """,
            (
                gid,
                data["title_en"],
                data.get("title_mr") or data["title_en"],
                data.get("meeting_type", "Gram Sabha"),
                data["meeting_date"],
                data.get("venue", "Gram Panchayat Hall"),
                json.dumps(agenda, ensure_ascii=False),
                now,
                now,
            ),
        )
        row = self.db.query_one("SELECT * FROM gram_sabha_meetings WHERE id = ?", (gid,))
        assert row is not None
        row["agenda"] = agenda
        self.db.enqueue_sync("gram_sabha_meetings", gid, "UPSERT", {
            "id": gid,
            "title_en": row["title_en"],
            "title_mr": row["title_mr"],
            "meeting_type": row["meeting_type"],
            "meeting_date": row["meeting_date"],
            "venue": row["venue"],
            "agenda_items": agenda,
            "is_past": False,
            "created_at": now,
            "updated_at": now,
        })
        return row

    def complete_gram_sabha(self, meeting_id: str, attendance: int, resolutions: str) -> None:
        now = utc_now_iso()
        self.db.execute(
            "UPDATE gram_sabha_meetings SET attendance_count = ?, resolutions_summary = ?, is_past = 1, updated_at = ? WHERE id = ?",
            (attendance, resolutions, now, meeting_id),
        )
        row = self.db.query_one("SELECT * FROM gram_sabha_meetings WHERE id = ?", (meeting_id,))
        if row:
            self.db.enqueue_sync("gram_sabha_meetings", meeting_id, "UPSERT", {
                "id": meeting_id,
                "title_en": row["title_en"],
                "title_mr": row["title_mr"],
                "meeting_type": row["meeting_type"],
                "meeting_date": row["meeting_date"],
                "venue": row["venue"],
                "attendance_count": attendance,
                "resolutions_summary": resolutions,
                "is_past": True,
                "updated_at": now,
            })

    # --- Users & RBAC ---
    def list_users(self) -> list[dict[str, Any]]:
        return self.db.query_all("SELECT * FROM profiles ORDER BY created_at ASC")

    def create_user(self, data: dict[str, Any]) -> dict[str, Any]:
        uid = str(uuid.uuid4())
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO profiles (
                id, full_name, phone, role, department, ward, preferred_lang, is_active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                uid,
                data["full_name"],
                data["phone"],
                data["role"],
                data.get("department", "Administration"),
                int(data.get("ward", 1)),
                data.get("preferred_lang", "mr"),
                now,
                now,
            ),
        )
        row = self.db.query_one("SELECT * FROM profiles WHERE id = ?", (uid,))
        assert row is not None
        return row

    def toggle_user_active(self, user_id: str) -> None:
        self.db.execute(
            "UPDATE profiles SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END, updated_at = ? WHERE id = ?",
            (utc_now_iso(), user_id),
        )

    def update_user_role(self, user_id: str, role: str) -> None:
        self.db.execute(
            "UPDATE profiles SET role = ?, updated_at = ? WHERE id = ?",
            (role, utc_now_iso(), user_id),
        )

    # --- SMS Audit Logs ---
    def list_sms_logs(self) -> list[dict[str, Any]]:
        return self.db.query_all("SELECT * FROM sms_logs ORDER BY created_at DESC LIMIT 100")

    def insert_sms_log(
        self,
        phone: str,
        body: str,
        event_type: str,
        adapter: str,
        status: str,
        entity_type: str | None = None,
        entity_id: str | None = None,
        direction: str = "outbound",
    ) -> None:
        self.db.execute(
            """
            INSERT INTO sms_logs (
                id, direction, phone_number, message_body, event_type,
                adapter_used, delivery_status, related_entity_type, related_entity_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (str(uuid.uuid4()), direction, phone, body, event_type, adapter, status, entity_type, entity_id, utc_now_iso()),
        )

    # --- Live Village Utility Status (Feature #6) ---
    def list_utilities(self) -> list[dict[str, Any]]:
        return self.db.query_all("SELECT * FROM utility_status ORDER BY id ASC")

    def update_utility_status(self, util_id: str, status: str, detail_en: str, detail_mr: str) -> None:
        now = utc_now_iso()
        self.db.execute(
            "UPDATE utility_status SET status = ?, detail_en = ?, detail_mr = ?, updated_at = ? WHERE id = ?",
            (status, detail_en, detail_mr, now, util_id),
        )
        row = self.db.query_one("SELECT * FROM utility_status WHERE id = ?", (util_id,))
        if row:
            self.db.enqueue_sync("utility_status", util_id, "UPSERT", row)

    # --- QR Site Work Citizen Audit (Feature #1) ---
    def record_work_audit(self, work_id: str, verified: bool) -> dict[str, Any] | None:
        col = "verified_votes" if verified else "flagged_votes"
        self.db.execute(
            f"UPDATE works SET {col} = {col} + 1, updated_at = ? WHERE id = ?",
            (utc_now_iso(), work_id),
        )
        row = self.db.query_one("SELECT * FROM works WHERE id = ?", (work_id,))
        if row:
            photos = json.loads(row.get("photo_urls_json") or "[]")
            self.db.enqueue_sync("works", work_id, "UPSERT", {
                "id": work_id,
                "work_code": row["work_code"],
                "title_en": row["title_en"],
                "title_mr": row["title_mr"],
                "location_text": row["location_text"],
                "ward": row["ward"],
                "department": row["department"],
                "contractor_name": row.get("contractor_name", ""),
                "estimated_cost": row["estimated_cost"],
                "amount_spent": row.get("amount_spent", 0),
                "financial_year": row.get("financial_year", "2026-27"),
                "start_date": row["start_date"],
                "expected_end_date": row["expected_end_date"],
                "progress_percent": row.get("progress_percent", 0),
                "status": row["status"],
                "photo_urls": [p for p in photos if str(p).startswith(("http://", "https://", "data:"))],
                "verified_votes": row["verified_votes"],
                "flagged_votes": row["flagged_votes"],
                "updated_at": row["updated_at"],
            })
        return row

    # --- Villager Web Citizen Registration & Admin Verification ---
    @staticmethod
    def _hash_password(password: str) -> str:
        salt = secrets.token_hex(8)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000).hex()
        return f"pbkdf2${salt}${digest}"

    @staticmethod
    def _verify_password(password: str, stored_hash: str) -> bool:
        parts = stored_hash.split("$")
        if len(parts) != 3 or parts[0] != "pbkdf2":
            return False
        _, salt, expected_hex = parts
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000).hex()
        return hmac.compare_digest(candidate, expected_hex)

    @staticmethod
    def _safe_citizen(row: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in row.items() if k != "password_hash"}

    def list_citizen_accounts(self) -> list[dict[str, Any]]:
        rows = self.db.query_all(
            """
            SELECT * FROM citizen_accounts
            ORDER BY CASE approval_status WHEN 'Pending' THEN 0 WHEN 'Approved' THEN 1 ELSE 2 END,
                     created_at DESC
            """
        )
        return [self._safe_citizen(r) for r in rows]

    def get_citizen_account_by_voter_id(self, voter_id: str) -> dict[str, Any] | None:
        clean_vid = voter_id.strip().upper()
        row = self.db.query_one("SELECT * FROM citizen_accounts WHERE UPPER(voter_id) = ?", (clean_vid,))
        return self._safe_citizen(row) if row else None

    def register_citizen_account(self, data: dict[str, Any]) -> dict[str, Any]:
        clean_vid = data["voter_id"].strip().upper()
        existing = self.db.query_one("SELECT id FROM citizen_accounts WHERE UPPER(voter_id) = ?", (clean_vid,))
        if existing:
            raise ValueError("Voter ID is already registered.")
        cid = str(uuid.uuid4())
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO citizen_accounts (
                id, full_name, voter_id, password_hash, phone, ward, photo_data_url,
                approval_status, rejection_reason, reviewed_by, reviewed_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', '', '', NULL, ?, ?)
            """,
            (
                cid,
                data["full_name"].strip(),
                clean_vid,
                self._hash_password(data["password"]),
                (data.get("phone") or "").strip(),
                int(data.get("ward") or 1),
                data.get("photo_data_url") or "",
                now,
                now,
            ),
        )
        row = self.db.query_one("SELECT * FROM citizen_accounts WHERE id = ?", (cid,))
        assert row is not None
        self.db.enqueue_sync("citizen_accounts", cid, "UPSERT", dict(row))
        return self._safe_citizen(row)

    def authenticate_citizen(self, identifier: str, password: str) -> tuple[str, dict[str, Any] | None]:
        ident = identifier.strip()
        row = self.db.query_one(
            "SELECT * FROM citizen_accounts WHERE UPPER(voter_id) = UPPER(?) OR LOWER(full_name) = LOWER(?)",
            (ident, ident),
        )
        if not row:
            return ("not_found", None)
        if not self._verify_password(password, row["password_hash"]):
            return ("wrong_password", None)
        return ("ok", self._safe_citizen(row))

    def review_citizen_account(
        self,
        citizen_id: str,
        approved: bool,
        reviewer_name: str = "Admin",
        reason: str = "",
    ) -> dict[str, Any] | None:
        now = utc_now_iso()
        status = "Approved" if approved else "Rejected"
        self.db.execute(
            """
            UPDATE citizen_accounts
            SET approval_status = ?, rejection_reason = ?, reviewed_by = ?, reviewed_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (status, "" if approved else reason.strip(), reviewer_name, now, now, citizen_id),
        )
        row = self.db.query_one("SELECT * FROM citizen_accounts WHERE id = ?", (citizen_id,))
        if row:
            self.db.enqueue_sync("citizen_accounts", citizen_id, "UPSERT", dict(row))
        return self._safe_citizen(row) if row else None

    # --- Persistent App Config (survives desktop app restarts) ---
    def get_config(self, key: str, default: str = "") -> str:
        row = self.db.query_one("SELECT value FROM app_config WHERE key = ?", (key,))
        return str(row["value"]) if row else default

    def set_config(self, key: str, value: str) -> None:
        self.db.execute(
            """
            INSERT INTO app_config (key, value, updated_at) VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (key, value, utc_now_iso()),
        )

    def load_sms_settings(self, settings: Any) -> None:
        """Apply persisted SMS, LAN Bridge, UPI & PIN settings onto AppSettings at startup."""
        for key, attr in (
            ("sms_adapter", "sms_adapter"),
            ("android_sms_gateway_url", "android_sms_gateway_url"),
            ("android_sms_gateway_token", "android_sms_gateway_token"),
            ("sms_test_phone", "sms_test_phone"),
            ("fast2sms_api_key", "fast2sms_api_key"),
            ("msg91_auth_key", "msg91_auth_key"),
            ("msg91_template_id", "msg91_template_id"),
            ("portal_base_url", "portal_base_url"),
            ("office_upi_id", "office_upi_id"),
            ("admin_pin", "admin_pin"),
        ):
            val = self.get_config(key)
            if val != "":
                setattr(settings, attr, val)
        lan_val = self.get_config("allow_lan_bridge")
        if lan_val in ("1", "true", "True"):
            settings.allow_lan_bridge = True
        elif lan_val in ("0", "false", "False"):
            settings.allow_lan_bridge = False

    def save_sms_settings(self, settings: Any) -> None:
        """Persist SMS, LAN Bridge, UPI & PIN settings to SQLite app_config."""
        for key, attr in (
            ("sms_adapter", "sms_adapter"),
            ("android_sms_gateway_url", "android_sms_gateway_url"),
            ("android_sms_gateway_token", "android_sms_gateway_token"),
            ("sms_test_phone", "sms_test_phone"),
            ("fast2sms_api_key", "fast2sms_api_key"),
            ("msg91_auth_key", "msg91_auth_key"),
            ("msg91_template_id", "msg91_template_id"),
            ("portal_base_url", "portal_base_url"),
            ("office_upi_id", "office_upi_id"),
            ("admin_pin", "admin_pin"),
        ):
            self.set_config(key, str(getattr(settings, attr, "") or ""))
        self.set_config("allow_lan_bridge", "1" if getattr(settings, "allow_lan_bridge", False) else "0")

    # --- Emergency Services Directory (Live synced to Villager Web) ---
    def list_emergency_services(self, category: str = "All", active_only: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM emergency_services WHERE 1=1"
        params: list[Any] = []
        if active_only:
            sql += " AND is_active = 1"
        if category and category != "All":
            sql += " AND category = ?"
            params.append(category)
        sql += " ORDER BY is_active DESC, category ASC, name_en ASC"
        rows = self.db.query_all(sql, tuple(params))
        for r in rows:
            r["is_active"] = bool(r.get("is_active", 1))
        return rows

    def create_emergency_service(self, data: dict[str, Any]) -> dict[str, Any]:
        eid = str(uuid.uuid4())
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO emergency_services (
                id, name_en, name_mr, category, contact_number, secondary_number,
                address, ward, availability, notes, is_active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                eid,
                data["name_en"].strip(),
                (data.get("name_mr") or data["name_en"]).strip(),
                data["category"].strip(),
                data["contact_number"].strip(),
                (data.get("secondary_number") or "").strip(),
                (data.get("address") or "").strip(),
                int(data.get("ward") or 0),
                (data.get("availability") or "24x7").strip(),
                (data.get("notes") or "").strip(),
                now,
                now,
            ),
        )
        row = self.db.query_one("SELECT * FROM emergency_services WHERE id = ?", (eid,))
        assert row is not None
        row["is_active"] = bool(row["is_active"])
        self.db.enqueue_sync("emergency_services", eid, "UPSERT", dict(row))
        return row

    def update_emergency_service(self, service_id: str, data: dict[str, Any]) -> dict[str, Any] | None:
        now = utc_now_iso()
        self.db.execute(
            """
            UPDATE emergency_services
            SET name_en = ?, name_mr = ?, category = ?, contact_number = ?, secondary_number = ?,
                address = ?, ward = ?, availability = ?, notes = ?, is_active = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                data["name_en"].strip(),
                (data.get("name_mr") or data["name_en"]).strip(),
                data["category"].strip(),
                data["contact_number"].strip(),
                (data.get("secondary_number") or "").strip(),
                (data.get("address") or "").strip(),
                int(data.get("ward") or 0),
                (data.get("availability") or "24x7").strip(),
                (data.get("notes") or "").strip(),
                1 if data.get("is_active", True) else 0,
                now,
                service_id,
            ),
        )
        row = self.db.query_one("SELECT * FROM emergency_services WHERE id = ?", (service_id,))
        if row:
            row["is_active"] = bool(row["is_active"])
            self.db.enqueue_sync("emergency_services", service_id, "UPSERT", dict(row))
        return row

    def toggle_emergency_active(self, service_id: str) -> None:
        self.db.execute(
            "UPDATE emergency_services SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END, updated_at = ? WHERE id = ?",
            (utc_now_iso(), service_id),
        )
        row = self.db.query_one("SELECT * FROM emergency_services WHERE id = ?", (service_id,))
        if row:
            row["is_active"] = bool(row["is_active"])
            self.db.enqueue_sync("emergency_services", service_id, "UPSERT", dict(row))

    def delete_emergency_service(self, service_id: str) -> None:
        self.db.execute("DELETE FROM emergency_services WHERE id = ?", (service_id,))
        self.db.enqueue_sync("emergency_services", service_id, "DELETE", {"id": service_id})

    # --- Digital Document Signing Desk (Sarpanch / Gram Sevak / Talathi E-Sign) ---
    def list_sign_requests(self, status: str = "All") -> list[dict[str, Any]]:
        sql = "SELECT * FROM document_sign_requests WHERE 1=1"
        params: list[Any] = []
        if status and status != "All":
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY CASE status WHEN 'Pending' THEN 0 WHEN 'Signed' THEN 1 ELSE 2 END, created_at DESC"
        return self.db.query_all(sql, tuple(params))

    def create_sign_request(self, data: dict[str, Any]) -> dict[str, Any]:
        sid = str(uuid.uuid4())
        now = utc_now_iso()
        cnt = self.db.query_one("SELECT COUNT(*) AS cnt FROM document_sign_requests")
        seq = (int(cnt["cnt"]) if cnt else 0) + 1
        req_no = f"SIGN{datetime.now().year}-{seq:03d}"
        self.db.execute(
            """
            INSERT INTO document_sign_requests (
                id, request_no, citizen_name, citizen_phone, ward, document_title,
                signatory_role, citizen_notes, original_doc_name, original_doc_data_url,
                status, signed_doc_data_url, signed_by_name, official_remarks,
                signature_hash, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', '', '', '', '', ?, ?)
            """,
            (
                sid,
                req_no,
                data["citizen_name"].strip(),
                data["citizen_phone"].strip(),
                int(data.get("ward") or 1),
                data["document_title"].strip(),
                (data.get("signatory_role") or "Sarpanch").strip(),
                (data.get("citizen_notes") or "").strip(),
                (data.get("original_doc_name") or "").strip(),
                data.get("original_doc_data_url") or "",
                now,
                now,
            ),
        )
        row = self.db.query_one("SELECT * FROM document_sign_requests WHERE id = ?", (sid,))
        assert row is not None
        self.db.enqueue_sync("document_sign_requests", sid, "UPSERT", dict(row))
        return row

    def complete_sign_request(
        self,
        req_id: str,
        status: str,
        signed_by_name: str,
        official_remarks: str = "",
        signed_doc_data_url: str = "",
        signature_hash: str = "",
    ) -> dict[str, Any] | None:
        now = utc_now_iso()
        self.db.execute(
            """
            UPDATE document_sign_requests
            SET status = ?, signed_by_name = ?, official_remarks = ?,
                signed_doc_data_url = ?, signature_hash = ?, updated_at = ?
            WHERE id = ?
            """,
            (status, signed_by_name, official_remarks, signed_doc_data_url, signature_hash, now, req_id),
        )
        row = self.db.query_one("SELECT * FROM document_sign_requests WHERE id = ?", (req_id,))
        if row:
            self.db.enqueue_sync("document_sign_requests", req_id, "UPSERT", dict(row))
        return row

    # --- House & Water Tax Assessments + UPI Receipt Verification ---
    def list_tax_assessments(self, search: str = "", status: str = "All") -> list[dict[str, Any]]:
        sql = "SELECT * FROM tax_assessments WHERE 1=1"
        params: list[Any] = []
        if status and status != "All":
            sql += " AND status = ?"
            params.append(status)
        if search.strip():
            q = f"%{search.strip()}%"
            sql += " AND (property_no LIKE ? OR owner_name LIKE ? OR owner_phone LIKE ? OR utr_ref LIKE ? OR receipt_no LIKE ?)"
            params.extend([q, q, q, q, q])
        sql += " ORDER BY CASE status WHEN 'Verification Pending' THEN 0 WHEN 'Unpaid' THEN 1 ELSE 2 END, property_no ASC"
        return self.db.query_all(sql, tuple(params))

    def create_tax_assessment(self, data: dict[str, Any]) -> dict[str, Any]:
        tid = str(uuid.uuid4())
        now = utc_now_iso()
        cnt = self.db.query_one("SELECT COUNT(*) AS cnt FROM tax_assessments")
        seq = (int(cnt["cnt"]) if cnt else 0) + 101
        prop_no = str(data.get("property_no") or "").strip().upper() or f"GP-H-{seq}"
        self.db.execute(
            """
            INSERT INTO tax_assessments (
                id, property_no, owner_name, owner_phone, ward, house_tax, water_tax,
                paid_amount, utr_ref, receipt_no, receipt_pdf_data_url, status,
                financial_year, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, '', '', '', 'Unpaid', ?, ?, ?)
            """,
            (
                tid,
                prop_no,
                data["owner_name"].strip(),
                (data.get("owner_phone") or "").strip(),
                int(data.get("ward") or 1),
                float(data.get("house_tax") or 0),
                float(data.get("water_tax") or 0),
                data.get("financial_year") or "2026-27",
                now,
                now,
            ),
        )
        created = self.db.query_one("SELECT * FROM tax_assessments WHERE id = ?", (tid,)) or {}
        if created:
            self.db.enqueue_sync("tax_assessments", tid, "UPSERT", dict(created))
        return created

    def submit_tax_payment_claim(self, tax_id: str, paid_amount: float, utr_ref: str) -> dict[str, Any] | None:
        now = utc_now_iso()
        self.db.execute(
            """
            UPDATE tax_assessments
            SET paid_amount = ?, utr_ref = ?, status = 'Verification Pending', updated_at = ?
            WHERE id = ?
            """,
            (float(paid_amount), utr_ref.strip().upper(), now, tax_id),
        )
        updated = self.db.query_one("SELECT * FROM tax_assessments WHERE id = ?", (tax_id,))
        if updated:
            self.db.enqueue_sync("tax_assessments", tax_id, "UPSERT", dict(updated))
        return updated

    def verify_and_issue_tax_receipt(
        self,
        tax_id: str,
        approved: bool,
        receipt_no: str = "",
        receipt_pdf_data_url: str = "",
    ) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM tax_assessments WHERE id = ?", (tax_id,))
        if not row:
            return None
        now = utc_now_iso()
        if approved:
            due = float(row["house_tax"]) + float(row["water_tax"])
            paid = float(row["paid_amount"] or due)
            if not receipt_no:
                cnt = self.db.query_one("SELECT COUNT(*) AS cnt FROM tax_assessments WHERE receipt_no != ''")
                seq = (int(cnt["cnt"]) if cnt else 0) + 1
                receipt_no = f"RCPT-{datetime.now().year}-{seq:03d}"
            self.db.execute(
                """
                UPDATE tax_assessments
                SET status = 'Paid', paid_amount = ?, receipt_no = ?, receipt_pdf_data_url = ?, paid_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (paid, receipt_no, receipt_pdf_data_url, now, now, tax_id),
            )
            # Record official Income entry in Finance Ledger automatically!
            self.create_finance_tx({
                "tx_type": "income",
                "category": "House & Water Tax",
                "title": f"Tax Receipt {receipt_no} — {row['property_no']} ({row['owner_name']})",
                "amount": paid,
                "tx_date": datetime.now().strftime("%Y-%m-%d"),
                "reference_no": row.get("utr_ref") or receipt_no,
            })
        else:
            self.db.execute(
                "UPDATE tax_assessments SET status = 'Unpaid', updated_at = ? WHERE id = ?",
                (now, tax_id),
            )
        updated = self.db.query_one("SELECT * FROM tax_assessments WHERE id = ?", (tax_id,))
        if updated:
            self.db.enqueue_sync("tax_assessments", tax_id, "UPSERT", dict(updated))
        return updated

    # --- Public Document / Certificate QR Token Verification ---
    def verify_document_token(self, raw_token: str) -> dict[str, Any] | None:
        tok = raw_token.strip()
        if "|" in tok:
            tok = tok.split("|")[-1].strip()
        if "#verify=" in tok:
            tok = tok.split("#verify=", 1)[1].strip()
        if not tok:
            return None

        village = self.get_village_profile()
        gp_label = f"{village.get('village_name_en', 'Awasari Khurd')} ({village.get('village_name_mr', 'अवसरी खुर्द')})"

        cert = self.db.query_one(
            """
            SELECT application_no, applicant_name, ward, certificate_type, status, verified_by,
                   issued_qr_token, signed_at, applied_at
            FROM certificate_applications
            WHERE UPPER(issued_qr_token) = UPPER(?) OR UPPER(application_no) = UPPER(?)
            LIMIT 1
            """,
            (tok, tok),
        )
        if cert:
            return {
                "found": True,
                "kind": "Official Certificate (दाखला)",
                "ref_no": cert["application_no"],
                "title": cert["certificate_type"],
                "holder_name": cert["applicant_name"],
                "ward": cert.get("ward") or 1,
                "status": cert["status"],
                "verified_by": cert.get("verified_by") or "Pending Verification",
                "hash_token": cert.get("issued_qr_token") or "—",
                "issued_at": str(cert.get("signed_at") or cert["applied_at"])[:19].replace("T", " "),
                "village": gp_label,
            }

        sig = self.db.query_one(
            """
            SELECT request_no, citizen_name, ward, document_title, signatory_role, status,
                   signed_by_name, signature_hash, updated_at
            FROM document_sign_requests
            WHERE UPPER(signature_hash) = UPPER(?) OR UPPER(request_no) = UPPER(?)
            LIMIT 1
            """,
            (tok, tok),
        )
        if sig:
            return {
                "found": True,
                "kind": "Digitally Signed Document (E-Sign)",
                "ref_no": sig["request_no"],
                "title": sig["document_title"],
                "holder_name": sig["citizen_name"],
                "ward": sig.get("ward") or 1,
                "status": sig["status"],
                "verified_by": sig.get("signed_by_name") or sig["signatory_role"],
                "hash_token": sig.get("signature_hash") or "—",
                "issued_at": str(sig["updated_at"])[:19].replace("T", " "),
                "village": gp_label,
            }

        tax = self.db.query_one(
            """
            SELECT property_no, owner_name, ward, paid_amount, utr_ref, receipt_no, status, paid_at, updated_at
            FROM tax_assessments
            WHERE UPPER(receipt_no) = UPPER(?) OR UPPER(property_no) = UPPER(?)
            LIMIT 1
            """,
            (tok, tok),
        )
        if tax:
            return {
                "found": True,
                "kind": "Property & Water Tax Receipt (कर पावती)",
                "ref_no": tax.get("receipt_no") or tax["property_no"],
                "title": f"Property {tax['property_no']} — Rs. {float(tax['paid_amount']):,.0f}",
                "holder_name": tax["owner_name"],
                "ward": tax.get("ward") or 1,
                "status": tax["status"],
                "verified_by": f"Grampanchayat Account Desk (UTR: {tax.get('utr_ref') or 'N/A'})",
                "hash_token": tax.get("receipt_no") or tax["property_no"],
                "issued_at": str(tax.get("paid_at") or tax["updated_at"])[:19].replace("T", " "),
                "village": gp_label,
            }
        return None
