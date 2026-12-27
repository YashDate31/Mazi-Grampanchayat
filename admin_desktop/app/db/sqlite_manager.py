"""Thread-safe local SQLite mirror + offline sync_queue manager."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from threading import RLock
from typing import Any

from app.db.models import utc_now_iso


SCHEMA_DDL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS village_profile (
    id TEXT PRIMARY KEY,
    village_name_en TEXT NOT NULL,
    village_name_mr TEXT NOT NULL,
    taluka_en TEXT NOT NULL,
    taluka_mr TEXT NOT NULL,
    district_en TEXT NOT NULL,
    district_mr TEXT NOT NULL,
    pincode TEXT NOT NULL,
    total_wards INTEGER NOT NULL DEFAULT 6,
    helpline_phone TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    phone TEXT,
    role TEXT NOT NULL DEFAULT 'staff',
    department TEXT DEFAULT '',
    ward INTEGER,
    preferred_lang TEXT NOT NULL DEFAULT 'mr',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS complaints (
    id TEXT PRIMARY KEY,
    ticket_number TEXT NOT NULL UNIQUE,
    citizen_id TEXT,
    citizen_name TEXT NOT NULL,
    citizen_phone TEXT NOT NULL,
    citizen_preferred_lang TEXT NOT NULL DEFAULT 'mr',
    ward INTEGER NOT NULL,
    location_text TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    title_mr TEXT DEFAULT '',
    description TEXT NOT NULL,
    description_mr TEXT DEFAULT '',
    photo_urls_json TEXT NOT NULL DEFAULT '[]',
    after_photo_urls_json TEXT NOT NULL DEFAULT '[]',
    citizen_verified INTEGER,
    priority TEXT NOT NULL DEFAULT 'Medium',
    status TEXT NOT NULL DEFAULT 'Pending',
    assigned_department TEXT DEFAULT '',
    assigned_staff_id TEXT,
    sla_deadline TEXT NOT NULL,
    resolved_at TEXT,
    resolution_notes TEXT DEFAULT '',
    citizen_rating INTEGER,
    citizen_feedback TEXT DEFAULT '',
    ai_summary_en TEXT DEFAULT '',
    ai_summary_mr TEXT DEFAULT '',
    ai_reasoning TEXT DEFAULT '',
    is_ai_triaged INTEGER NOT NULL DEFAULT 0,
    embedding_json TEXT,
    source_channel TEXT NOT NULL DEFAULT 'admin',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS complaint_timeline (
    id TEXT PRIMARY KEY,
    complaint_id TEXT NOT NULL,
    status TEXT NOT NULL,
    stage_title_en TEXT NOT NULL,
    stage_title_mr TEXT NOT NULL,
    note TEXT DEFAULT '',
    actor_id TEXT,
    actor_name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS works (
    id TEXT PRIMARY KEY,
    work_code TEXT NOT NULL UNIQUE,
    title_en TEXT NOT NULL,
    title_mr TEXT NOT NULL,
    location_text TEXT NOT NULL,
    ward INTEGER NOT NULL,
    department TEXT NOT NULL,
    contractor_name TEXT DEFAULT '',
    estimated_cost REAL NOT NULL DEFAULT 0,
    amount_spent REAL NOT NULL DEFAULT 0,
    financial_year TEXT NOT NULL DEFAULT '2026-27',
    start_date TEXT NOT NULL,
    expected_end_date TEXT NOT NULL,
    actual_end_date TEXT,
    progress_percent INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'In Progress',
    photo_urls_json TEXT NOT NULL DEFAULT '[]',
    verified_votes INTEGER NOT NULL DEFAULT 0,
    flagged_votes INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS schemes (
    id TEXT PRIMARY KEY,
    name_en TEXT NOT NULL,
    name_mr TEXT NOT NULL,
    category TEXT NOT NULL,
    department TEXT NOT NULL,
    description_en TEXT NOT NULL,
    description_mr TEXT NOT NULL,
    eligibility_en TEXT NOT NULL,
    eligibility_mr TEXT NOT NULL,
    eligibility_tags_json TEXT NOT NULL DEFAULT '[]',
    benefit_amount_text TEXT NOT NULL,
    required_documents_en_json TEXT NOT NULL DEFAULT '[]',
    required_documents_mr_json TEXT NOT NULL DEFAULT '[]',
    application_url TEXT DEFAULT '',
    applications_count INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notices (
    id TEXT PRIMARY KEY,
    title_en TEXT NOT NULL,
    title_mr TEXT NOT NULL,
    body_en TEXT NOT NULL,
    body_mr TEXT NOT NULL,
    sms_text_mr TEXT DEFAULT '',
    sms_text_en TEXT DEFAULT '',
    category TEXT NOT NULL DEFAULT 'General',
    target_audience TEXT NOT NULL DEFAULT 'All Villagers',
    channel TEXT NOT NULL DEFAULT 'Both',
    status TEXT NOT NULL DEFAULT 'Sent',
    is_urgent INTEGER NOT NULL DEFAULT 0,
    scheduled_at TEXT,
    sent_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS certificate_applications (
    id TEXT PRIMARY KEY,
    application_no TEXT NOT NULL UNIQUE,
    applicant_name TEXT NOT NULL,
    applicant_phone TEXT NOT NULL,
    ward INTEGER,
    certificate_type TEXT NOT NULL,
    submitted_doc_checklist_json TEXT NOT NULL DEFAULT '[]',
    uploaded_docs_json TEXT NOT NULL DEFAULT '[]',
    doc_verification_notes TEXT DEFAULT '',
    verified_by TEXT DEFAULT '',
    issued_pdf_data_url TEXT DEFAULT '',
    issued_qr_token TEXT DEFAULT '',
    signed_at TEXT,
    status TEXT NOT NULL DEFAULT 'Pending',
    sla_deadline TEXT,
    remarks TEXT DEFAULT '',
    applied_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS financial_transactions (
    id TEXT PRIMARY KEY,
    financial_year TEXT NOT NULL DEFAULT '2026-27',
    tx_type TEXT NOT NULL,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    title_mr TEXT DEFAULT '',
    amount REAL NOT NULL,
    tx_date TEXT NOT NULL,
    work_id TEXT,
    reference_no TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS waste_schedules (
    id TEXT PRIMARY KEY,
    ward INTEGER NOT NULL,
    area_name TEXT NOT NULL,
    collection_time TEXT NOT NULL,
    assigned_worker TEXT NOT NULL,
    vehicle_number TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Pending',
    schedule_date TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS gram_sabha_meetings (
    id TEXT PRIMARY KEY,
    title_en TEXT NOT NULL,
    title_mr TEXT NOT NULL,
    meeting_type TEXT NOT NULL DEFAULT 'Gram Sabha',
    meeting_date TEXT NOT NULL,
    venue TEXT NOT NULL DEFAULT 'Gram Panchayat Hall',
    agenda_items_json TEXT NOT NULL DEFAULT '[]',
    resolutions_summary TEXT DEFAULT '',
    attendance_count INTEGER NOT NULL DEFAULT 0,
    is_past INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sms_logs (
    id TEXT PRIMARY KEY,
    direction TEXT NOT NULL DEFAULT 'outbound',
    phone_number TEXT NOT NULL,
    message_body TEXT NOT NULL,
    event_type TEXT NOT NULL,
    adapter_used TEXT NOT NULL,
    delivery_status TEXT NOT NULL DEFAULT 'sent',
    related_entity_type TEXT,
    related_entity_id TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS utility_status (
    id TEXT PRIMARY KEY,
    label_en TEXT NOT NULL,
    label_mr TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Normal',
    detail_en TEXT NOT NULL DEFAULT '',
    detail_mr TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS citizen_accounts (
    id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    voter_id TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    phone TEXT DEFAULT '',
    ward INTEGER NOT NULL DEFAULT 1,
    photo_data_url TEXT DEFAULT '',
    approval_status TEXT NOT NULL DEFAULT 'Pending',
    rejection_reason TEXT DEFAULT '',
    reviewed_by TEXT DEFAULT '',
    reviewed_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS app_config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS emergency_services (
    id TEXT PRIMARY KEY,
    name_en TEXT NOT NULL,
    name_mr TEXT NOT NULL,
    category TEXT NOT NULL,
    contact_number TEXT NOT NULL,
    secondary_number TEXT DEFAULT '',
    address TEXT DEFAULT '',
    ward INTEGER NOT NULL DEFAULT 0,
    availability TEXT NOT NULL DEFAULT '24x7',
    notes TEXT DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_sign_requests (
    id TEXT PRIMARY KEY,
    request_no TEXT NOT NULL UNIQUE,
    citizen_name TEXT NOT NULL,
    citizen_phone TEXT NOT NULL,
    ward INTEGER NOT NULL DEFAULT 1,
    document_title TEXT NOT NULL,
    signatory_role TEXT NOT NULL DEFAULT 'Sarpanch',
    citizen_notes TEXT DEFAULT '',
    original_doc_name TEXT DEFAULT '',
    original_doc_data_url TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Pending',
    signed_doc_data_url TEXT DEFAULT '',
    signed_by_name TEXT DEFAULT '',
    official_remarks TEXT DEFAULT '',
    signature_hash TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS panchayat_records_vault (
    id TEXT PRIMARY KEY,
    register_no TEXT NOT NULL UNIQUE,
    record_category TEXT NOT NULL DEFAULT 'Inward Letter (आवक)',
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    ward INTEGER NOT NULL DEFAULT 0,
    party_name TEXT DEFAULT '',
    record_date TEXT NOT NULL,
    file_name TEXT DEFAULT '',
    file_data_url TEXT DEFAULT '',
    sha256_hash TEXT DEFAULT '',
    is_archived INTEGER NOT NULL DEFAULT 0,
    created_by TEXT DEFAULT 'Gram Sevak',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    action_type TEXT NOT NULL,
    module_name TEXT NOT NULL,
    ref_id TEXT DEFAULT '',
    actor_name TEXT NOT NULL DEFAULT 'System',
    summary TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tax_assessments (
    id TEXT PRIMARY KEY,
    property_no TEXT NOT NULL UNIQUE,
    owner_name TEXT NOT NULL,
    owner_phone TEXT DEFAULT '',
    ward INTEGER NOT NULL DEFAULT 1,
    house_tax REAL NOT NULL DEFAULT 0,
    water_tax REAL NOT NULL DEFAULT 0,
    paid_amount REAL NOT NULL DEFAULT 0,
    utr_ref TEXT DEFAULT '',
    receipt_no TEXT DEFAULT '',
    receipt_pdf_data_url TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Unpaid',
    financial_year TEXT NOT NULL DEFAULT '2026-27',
    paid_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sync_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    client_updated_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sync_metadata (
    entity_type TEXT PRIMARY KEY,
    last_pulled_at TEXT NOT NULL
);
"""


class SQLiteManager:
    """Owns the local SQLite database connection, transactions, and sync queue."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False, timeout=15.0)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self.init_schema()

    def init_schema(self) -> None:
        with self._lock:
            self._conn.executescript(SCHEMA_DDL)
            # Safe migrations for existing local SQLite DBs
            migrations = [
                "ALTER TABLE complaints ADD COLUMN after_photo_urls_json TEXT NOT NULL DEFAULT '[]'",
                "ALTER TABLE complaints ADD COLUMN citizen_verified INTEGER",
                "ALTER TABLE works ADD COLUMN verified_votes INTEGER NOT NULL DEFAULT 0",
                "ALTER TABLE works ADD COLUMN flagged_votes INTEGER NOT NULL DEFAULT 0",
                "ALTER TABLE certificate_applications ADD COLUMN uploaded_docs_json TEXT NOT NULL DEFAULT '[]'",
                "ALTER TABLE certificate_applications ADD COLUMN doc_verification_notes TEXT DEFAULT ''",
                "ALTER TABLE certificate_applications ADD COLUMN verified_by TEXT DEFAULT ''",
                "ALTER TABLE certificate_applications ADD COLUMN issued_pdf_data_url TEXT DEFAULT ''",
                "ALTER TABLE certificate_applications ADD COLUMN issued_qr_token TEXT DEFAULT ''",
                "ALTER TABLE certificate_applications ADD COLUMN signed_at TEXT",
            ]
            for stmt in migrations:
                try:
                    self._conn.execute(stmt)
                except sqlite3.OperationalError:
                    pass
            self._conn.commit()

    def query_all(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self._lock:
            cur = self._conn.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]

    def query_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        with self._lock:
            cur = self._conn.execute(sql, params)
            row = cur.fetchone()
            return dict(row) if row else None

    def execute(self, sql: str, params: tuple[Any, ...] = (), commit: bool = True) -> None:
        with self._lock:
            self._conn.execute(sql, params)
            if commit:
                self._conn.commit()

    def executemany(self, sql: str, seq_of_params: list[tuple[Any, ...]], commit: bool = True) -> None:
        with self._lock:
            self._conn.executemany(sql, seq_of_params)
            if commit:
                self._conn.commit()

    def enqueue_sync(
        self,
        entity_type: str,
        entity_id: str,
        operation: str,
        payload: dict[str, Any],
    ) -> None:
        """Record an offline mutation for background cloud synchronization."""
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO sync_queue (
                    entity_type, entity_id, operation, payload_json,
                    client_updated_at, status, retry_count, created_at
                ) VALUES (?, ?, ?, ?, ?, 'pending', 0, ?)
                """,
                (entity_type, entity_id, operation, json.dumps(payload, ensure_ascii=False), now, now),
            )
            self._conn.commit()

    def pending_sync_count(self) -> int:
        row = self.query_one("SELECT COUNT(*) AS cnt FROM sync_queue WHERE status = 'pending'")
        return int(row["cnt"]) if row else 0

    def failed_sync_count(self) -> int:
        row = self.query_one("SELECT COUNT(*) AS cnt FROM sync_queue WHERE status = 'failed'")
        return int(row["cnt"]) if row else 0

    def backup_to_file(self, dest_path: Path) -> Path:
        """Create a crash-safe hot backup of the SQLite database."""
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            dst = sqlite3.connect(str(dest_path))
            try:
                self._conn.backup(dst)
            finally:
                dst.close()
        return dest_path

    def close(self) -> None:
        with self._lock:
            self._conn.close()
