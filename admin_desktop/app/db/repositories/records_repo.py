"""Comprehensive Records Vault, Unified Audit Trail & Disaster-Recovery Backup Repository."""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import mimetypes
import re
import tempfile
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import EXPORTS_DIR
from app.db.models import utc_now_iso
from app.db.sqlite_manager import SQLiteManager


VAULT_CATEGORIES = [
    "Inward Letter (आवक)",
    "Outward Dispatch (जावक)",
    "Govt Circular / GR (शासन निर्णय)",
    "Gram Sabha Resolution (ठराव)",
    "Property & Tax Receipt (कर पावती)",
    "Minor Office Memo / Voucher",
    "Asset & Inventory Register",
]


def _safe_filename(name: str, fallback: str = "file.bin") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(name or "").strip()).strip("_.")
    return cleaned[:90] or fallback


def _decode_data_url(data_url: str) -> tuple[bytes | None, str]:
    """Return raw bytes and file extension from a data: URL or local Path."""
    if not data_url:
        return None, ".bin"
    if data_url.startswith("data:") and "," in data_url:
        header, b64 = data_url.split(",", 1)
        ext = ".bin"
        if "pdf" in header:
            ext = ".pdf"
        elif "png" in header:
            ext = ".png"
        elif "jpeg" in header or "jpg" in header:
            ext = ".jpg"
        elif "webp" in header:
            ext = ".webp"
        elif "text/plain" in header:
            ext = ".txt"
        try:
            return base64.b64decode(b64), ext
        except Exception:
            return None, ext
    p = Path(data_url)
    if p.exists() and p.is_file():
        try:
            return p.read_bytes(), p.suffix or ".bin"
        except Exception:
            return None, ".bin"
    return None, ".bin"


def _fmt_size(raw: bytes | None, path: Path | None = None) -> str:
    n = 0
    if raw is not None:
        n = len(raw)
    elif path is not None and path.exists():
        n = path.stat().st_size
    if n <= 0:
        return "—"
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / (1024 * 1024):.2f} MB"


class RecordsRepository:
    """Zero-loss record archival across all 21 SQLite tables, attachments & office files."""

    def __init__(self, db: SQLiteManager) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Manual Inward / Outward & Paper Office Vault (panchayat_records_vault)
    # ------------------------------------------------------------------
    def _next_register_no(self) -> str:
        row = self.db.query_one("SELECT COUNT(*) AS cnt FROM panchayat_records_vault")
        seq = (int(row["cnt"]) if row else 0) + 1
        return f"REG-{datetime.now().strftime('%Y')}-{seq:04d}"

    def list_vault_records(
        self,
        category: str = "All",
        search: str = "",
        include_archived: bool = True,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM panchayat_records_vault WHERE 1=1"
        params: list[Any] = []
        if not include_archived:
            sql += " AND is_archived = 0"
        if category and category != "All":
            sql += " AND record_category = ?"
            params.append(category)
        if search.strip():
            q = f"%{search.strip()}%"
            sql += " AND (register_no LIKE ? OR title LIKE ? OR description LIKE ? OR party_name LIKE ? OR file_name LIKE ?)"
            params.extend([q, q, q, q, q])
        sql += " ORDER BY created_at DESC"
        return self.db.query_all(sql, tuple(params))

    def add_vault_record(self, data: dict[str, Any]) -> dict[str, Any]:
        rid = str(uuid.uuid4())
        reg_no = str(data.get("register_no") or "").strip() or self._next_register_no()
        now = utc_now_iso()
        rec_date = str(data.get("record_date") or datetime.now().strftime("%Y-%m-%d"))
        file_url = str(data.get("file_data_url") or "")
        raw_bytes, _ = _decode_data_url(file_url)
        sha = (
            hashlib.sha256(raw_bytes).hexdigest()[:16].upper()
            if raw_bytes
            else hashlib.sha256(f"{reg_no}|{data.get('title','')}|{now}".encode("utf-8")).hexdigest()[:16].upper()
        )
        self.db.execute(
            """
            INSERT INTO panchayat_records_vault (
                id, register_no, record_category, title, description, ward,
                party_name, record_date, file_name, file_data_url, sha256_hash,
                is_archived, created_by, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
            """,
            (
                rid,
                reg_no,
                data.get("record_category") or VAULT_CATEGORIES[0],
                data.get("title", "Untitled Office Record"),
                data.get("description", ""),
                int(data.get("ward", 0) or 0),
                data.get("party_name", ""),
                rec_date,
                data.get("file_name", ""),
                file_url,
                sha,
                data.get("created_by", "Gram Sevak"),
                now,
                now,
            ),
        )
        self.log_audit(
            action_type="VAULT_RECORD_ADDED",
            module_name="Office Register",
            ref_id=reg_no,
            actor_name=str(data.get("created_by") or "Gram Sevak"),
            summary=f"Archived '{data.get('title', reg_no)}' ({data.get('record_category', '')}) SHA={sha}",
        )
        return self.db.query_one("SELECT * FROM panchayat_records_vault WHERE id = ?", (rid,)) or {}

    def toggle_vault_archive(self, record_id: str, actor: str = "Official") -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM panchayat_records_vault WHERE id = ?", (record_id,))
        if not row:
            return None
        new_flag = 0 if int(row.get("is_archived", 0)) else 1
        now = utc_now_iso()
        self.db.execute(
            "UPDATE panchayat_records_vault SET is_archived = ?, updated_at = ? WHERE id = ?",
            (new_flag, now, record_id),
        )
        self.log_audit(
            action_type="VAULT_ARCHIVE_TOGGLED",
            module_name="Office Register",
            ref_id=row["register_no"],
            actor_name=actor,
            summary=f"Marked {row['register_no']} as {'Archived' if new_flag else 'Active'}",
        )
        return self.db.query_one("SELECT * FROM panchayat_records_vault WHERE id = ?", (record_id,))

    # ------------------------------------------------------------------
    # Audit Logs & Unified Chronological Trail
    # ------------------------------------------------------------------
    def log_audit(
        self,
        action_type: str,
        module_name: str,
        ref_id: str,
        actor_name: str,
        summary: str,
    ) -> None:
        self.db.execute(
            """
            INSERT INTO audit_logs (id, action_type, module_name, ref_id, actor_name, summary, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (str(uuid.uuid4()), action_type, module_name, ref_id, actor_name, summary, utc_now_iso()),
        )

    def list_audit_trail(self, module_filter: str = "All", search: str = "") -> list[dict[str, Any]]:
        """Merge explicit audit_logs with complaint_timeline, sms_logs & key DB mutations."""
        events: list[dict[str, Any]] = []

        for r in self.db.query_all("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 200"):
            events.append({
                "timestamp": r["created_at"],
                "module": r["module_name"],
                "action": r["action_type"],
                "ref_id": r["ref_id"],
                "actor": r["actor_name"],
                "summary": r["summary"],
            })

        for r in self.db.query_all(
            """
            SELECT ct.created_at, ct.status, ct.stage_title_en, ct.note, ct.actor_name, c.ticket_number
            FROM complaint_timeline ct
            LEFT JOIN complaints c ON c.id = ct.complaint_id
            ORDER BY ct.created_at DESC LIMIT 150
            """
        ):
            note = f" — {r['note']}" if r.get("note") else ""
            events.append({
                "timestamp": r["created_at"],
                "module": "Complaints Timeline",
                "action": f"STATUS_{str(r['status']).upper()}",
                "ref_id": r.get("ticket_number") or "—",
                "actor": r.get("actor_name") or "Staff",
                "summary": f"{r['stage_title_en']}{note}",
            })

        for r in self.db.query_all(
            "SELECT application_no, certificate_type, applicant_name, status, verified_by, issued_qr_token, updated_at FROM certificate_applications ORDER BY updated_at DESC LIMIT 100"
        ):
            tok = f" [QR: {r['issued_qr_token']}]" if r.get("issued_qr_token") else ""
            events.append({
                "timestamp": r["updated_at"],
                "module": "Certificates",
                "action": f"CERT_{str(r['status']).upper()}",
                "ref_id": r["application_no"],
                "actor": r.get("verified_by") or "Villager",
                "summary": f"{r['certificate_type']} for {r['applicant_name']} ({r['status']}){tok}",
            })

        for r in self.db.query_all(
            "SELECT request_no, document_title, citizen_name, status, signed_by_name, signature_hash, updated_at FROM document_sign_requests ORDER BY updated_at DESC LIMIT 100"
        ):
            h = f" [SHA: {r['signature_hash']}]" if r.get("signature_hash") else ""
            events.append({
                "timestamp": r["updated_at"],
                "module": "Digital E-Sign",
                "action": f"ESIGN_{str(r['status']).upper()}",
                "ref_id": r["request_no"],
                "actor": r.get("signed_by_name") or r["citizen_name"],
                "summary": f"{r['document_title']} ({r['status']}){h}",
            })

        for r in self.db.query_all(
            "SELECT full_name, voter_id, approval_status, reviewed_by, updated_at FROM citizen_accounts ORDER BY updated_at DESC LIMIT 100"
        ):
            events.append({
                "timestamp": r["updated_at"],
                "module": "Citizen Registry",
                "action": f"VOTER_{str(r['approval_status']).upper()}",
                "ref_id": r["voter_id"],
                "actor": r.get("reviewed_by") or "Self-Register",
                "summary": f"{r['full_name']} ({r['approval_status']})",
            })

        for r in self.db.query_all(
            "SELECT reference_no, tx_type, category, title, amount, created_at FROM financial_transactions ORDER BY created_at DESC LIMIT 100"
        ):
            events.append({
                "timestamp": r["created_at"],
                "module": "Finance",
                "action": f"TX_{str(r['tx_type']).upper()}",
                "ref_id": r.get("reference_no") or "LEDGER",
                "actor": "Accountant / Clerk",
                "summary": f"[{r['category']}] {r['title']} — Rs. {float(r['amount']):,.0f}",
            })

        for r in self.db.query_all(
            "SELECT created_at, phone_number, event_type, adapter_used, delivery_status, message_body FROM sms_logs ORDER BY created_at DESC LIMIT 100"
        ):
            events.append({
                "timestamp": r["created_at"],
                "module": "SMS Gateway",
                "action": str(r["event_type"]).upper(),
                "ref_id": r["phone_number"],
                "actor": r["adapter_used"],
                "summary": f"({r['delivery_status']}) {str(r['message_body'])[:90]}",
            })

        if module_filter and module_filter != "All":
            events = [e for e in events if e["module"] == module_filter]
        if search.strip():
            q = search.strip().lower()
            events = [
                e for e in events
                if q in str(e["ref_id"]).lower()
                or q in str(e["summary"]).lower()
                or q in str(e["actor"]).lower()
                or q in str(e["module"]).lower()
                or q in str(e["action"]).lower()
            ]
        events.sort(key=lambda x: str(x["timestamp"]), reverse=True)
        return events

    # ------------------------------------------------------------------
    # Master Document & Attachment Vault (ALL files across all tables + disk)
    # ------------------------------------------------------------------
    def gather_all_documents(self, category: str = "All", search: str = "") -> list[dict[str, Any]]:
        docs: list[dict[str, Any]] = []

        # 1. Issued Official Certificate PDFs + Supporting Docs uploaded by villagers
        for r in self.db.query_all("SELECT * FROM certificate_applications ORDER BY applied_at DESC"):
            issued_url = str(r.get("issued_pdf_data_url") or "")
            if issued_url:
                raw, _ = _decode_data_url(issued_url)
                docs.append({
                    "category": "Issued Certificates",
                    "ref_no": r["application_no"],
                    "title": f"{r['certificate_type']} (Official Signed PDF)",
                    "file_name": f"Certificate_{r['application_no']}.pdf",
                    "owner_name": r["applicant_name"],
                    "ward": f"Ward {r.get('ward') or 1}",
                    "date": str(r.get("signed_at") or r["applied_at"])[:10],
                    "sha_or_status": r.get("issued_qr_token") or r["status"],
                    "size_label": _fmt_size(raw),
                    "mime_hint": "pdf",
                    "src": issued_url,
                })
            try:
                uploads = json.loads(r.get("uploaded_docs_json") or "[]")
            except Exception:
                uploads = []
            for idx, u in enumerate(uploads):
                if not isinstance(u, dict):
                    continue
                du = str(u.get("data_url") or "")
                raw, ext = _decode_data_url(du)
                docs.append({
                    "category": "Cert Supporting Proofs",
                    "ref_no": r["application_no"],
                    "title": f"{r['certificate_type']} — Proof #{idx + 1}",
                    "file_name": u.get("name") or f"proof_{idx + 1}{ext}",
                    "owner_name": r["applicant_name"],
                    "ward": f"Ward {r.get('ward') or 1}",
                    "date": str(r["applied_at"])[:10],
                    "sha_or_status": u.get("status") or r["status"],
                    "size_label": _fmt_size(raw),
                    "mime_hint": "pdf" if (du.startswith("data:application/pdf") or str(u.get("name", "")).lower().endswith(".pdf")) else "image",
                    "src": du,
                })

        # 2. Digital E-Sign Desk (Originals + Signed PDFs/Images)
        for r in self.db.query_all("SELECT * FROM document_sign_requests ORDER BY created_at DESC"):
            orig_url = str(r.get("original_doc_data_url") or "")
            if orig_url:
                raw, ext = _decode_data_url(orig_url)
                docs.append({
                    "category": "E-Sign Originals",
                    "ref_no": r["request_no"],
                    "title": f"{r['document_title']} (Citizen Upload)",
                    "file_name": r.get("original_doc_name") or f"{r['request_no']}_orig{ext}",
                    "owner_name": r["citizen_name"],
                    "ward": f"Ward {r.get('ward') or 1}",
                    "date": str(r["created_at"])[:10],
                    "sha_or_status": r["status"],
                    "size_label": _fmt_size(raw),
                    "mime_hint": "pdf" if orig_url.startswith("data:application/pdf") else "image",
                    "src": orig_url,
                })
            sig_url = str(r.get("signed_doc_data_url") or "")
            if sig_url:
                raw, ext = _decode_data_url(sig_url)
                docs.append({
                    "category": "E-Sign Signed PDFs",
                    "ref_no": r["request_no"],
                    "title": f"{r['document_title']} (Signed by {r.get('signed_by_name') or r['signatory_role']})",
                    "file_name": f"Signed_{r['request_no']}{ext}",
                    "owner_name": r["citizen_name"],
                    "ward": f"Ward {r.get('ward') or 1}",
                    "date": str(r["updated_at"])[:10],
                    "sha_or_status": r.get("signature_hash") or "Signed",
                    "size_label": _fmt_size(raw),
                    "mime_hint": "pdf" if sig_url.startswith("data:application/pdf") else "image",
                    "src": sig_url,
                })

        # 3. Complaint Before & After Resolution Photos
        for r in self.db.query_all("SELECT * FROM complaints ORDER BY created_at DESC"):
            for field, tag in (("photo_urls_json", "Before"), ("after_photo_urls_json", "After Resolution")):
                try:
                    urls = json.loads(r.get(field) or "[]")
                except Exception:
                    urls = []
                for idx, src in enumerate(urls):
                    if not src:
                        continue
                    raw, ext = _decode_data_url(str(src))
                    docs.append({
                        "category": "Complaint Evidence",
                        "ref_no": r["ticket_number"],
                        "title": f"{r['title']} ({tag} Photo #{idx + 1})",
                        "file_name": f"{r['ticket_number']}_{tag.replace(' ', '_')}_{idx + 1}{ext}",
                        "owner_name": r["citizen_name"],
                        "ward": f"Ward {r.get('ward') or 1}",
                        "date": str(r["created_at"])[:10],
                        "sha_or_status": r["status"],
                        "size_label": _fmt_size(raw, Path(src) if not str(src).startswith("data:") else None),
                        "mime_hint": "image",
                        "src": str(src),
                    })

        # 4. Public Works Site Photos
        for r in self.db.query_all("SELECT * FROM works ORDER BY created_at DESC"):
            try:
                urls = json.loads(r.get("photo_urls_json") or "[]")
            except Exception:
                urls = []
            for idx, src in enumerate(urls):
                if not src:
                    continue
                raw, ext = _decode_data_url(str(src))
                docs.append({
                    "category": "Work Site Photos",
                    "ref_no": r["work_code"],
                    "title": f"{r['title_en']} (Site Photo #{idx + 1})",
                    "file_name": f"{r['work_code']}_photo_{idx + 1}{ext}",
                    "owner_name": r.get("contractor_name") or r["department"],
                    "ward": f"Ward {r.get('ward') or 1}",
                    "date": str(r["start_date"])[:10],
                    "sha_or_status": f"{r['progress_percent']}% ({r['status']})",
                    "size_label": _fmt_size(raw, Path(src) if not str(src).startswith("data:") else None),
                    "mime_hint": "image",
                    "src": str(src),
                })

        # 5. Registered Citizen Photos
        for r in self.db.query_all("SELECT * FROM citizen_accounts ORDER BY created_at DESC"):
            p_url = str(r.get("photo_data_url") or "")
            if p_url:
                raw, ext = _decode_data_url(p_url)
                docs.append({
                    "category": "Citizen Photos",
                    "ref_no": r["voter_id"],
                    "title": f"Citizen Profile Photo — {r['full_name']}",
                    "file_name": f"Citizen_{r['voter_id']}{ext}",
                    "owner_name": r["full_name"],
                    "ward": f"Ward {r.get('ward') or 1}",
                    "date": str(r["created_at"])[:10],
                    "sha_or_status": r["approval_status"],
                    "size_label": _fmt_size(raw),
                    "mime_hint": "image",
                    "src": p_url,
                })

        # 6. Manual Office Register / Paper Vault Uploads
        for r in self.db.query_all("SELECT * FROM panchayat_records_vault ORDER BY created_at DESC"):
            f_url = str(r.get("file_data_url") or "")
            raw, ext = _decode_data_url(f_url)
            mime_hint = "pdf" if (f_url.startswith("data:application/pdf") or str(r.get("file_name", "")).lower().endswith(".pdf")) else (
                "image" if f_url.startswith("data:image/") else "text"
            )
            docs.append({
                "category": "Office Register Uploads",
                "ref_no": r["register_no"],
                "title": f"{r['title']} ({r['record_category']})",
                "file_name": r.get("file_name") or f"{r['register_no']}_record{ext}",
                "owner_name": r.get("party_name") or r.get("created_by") or "Office",
                "ward": f"Ward {r['ward']}" if r.get("ward") else "Grampanchayat",
                "date": str(r["record_date"])[:10],
                "sha_or_status": r.get("sha256_hash") or "Stored",
                "size_label": _fmt_size(raw),
                "mime_hint": mime_hint,
                "src": f_url,
            })

        # 6b. Issued House & Water Tax Receipt PDFs
        for r in self.db.query_all("SELECT * FROM tax_assessments ORDER BY property_no ASC"):
            rec_url = str(r.get("receipt_pdf_data_url") or "")
            if rec_url:
                raw, _ = _decode_data_url(rec_url)
                docs.append({
                    "category": "Issued Tax Receipts",
                    "ref_no": r.get("receipt_no") or r["property_no"],
                    "title": f"House/Water Tax Receipt ({r['property_no']})",
                    "file_name": f"TaxReceipt_{r.get('receipt_no') or r['property_no']}.pdf",
                    "owner_name": r["owner_name"],
                    "ward": f"Ward {r.get('ward') or 1}",
                    "date": str(r.get("paid_at") or r["updated_at"])[:10],
                    "sha_or_status": r.get("utr_ref") or r["status"],
                    "size_label": _fmt_size(raw),
                    "mime_hint": "pdf",
                    "src": rec_url,
                })

        # 7. Saved Disk Exports (PDFs, CSVs, Backup ZIPs in exports/)
        if EXPORTS_DIR.exists():
            for fp in sorted(EXPORTS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
                if not fp.is_file():
                    continue
                suf = fp.suffix.lower()
                hint = "pdf" if suf == ".pdf" else ("zip" if suf == ".zip" else "csv")
                docs.append({
                    "category": "Saved Exports",
                    "ref_no": "EXPORT",
                    "title": f"Exported File ({suf.lstrip('.').upper()})",
                    "file_name": fp.name,
                    "owner_name": "Admin Desktop",
                    "ward": "All",
                    "date": datetime.fromtimestamp(fp.stat().st_mtime).strftime("%Y-%m-%d"),
                    "sha_or_status": "On Disk",
                    "size_label": _fmt_size(None, fp),
                    "mime_hint": hint,
                    "src": str(fp),
                })

        if category and category != "All":
            docs = [d for d in docs if d["category"] == category]
        if search.strip():
            q = search.strip().lower()
            docs = [
                d for d in docs
                if q in str(d["ref_no"]).lower()
                or q in str(d["title"]).lower()
                or q in str(d["file_name"]).lower()
                or q in str(d["owner_name"]).lower()
                or q in str(d["sha_or_status"]).lower()
            ]
        return docs

    # ------------------------------------------------------------------
    # Complete Record Inventory Counts Across ALL Tables
    # ------------------------------------------------------------------
    def get_complete_inventory_counts(self) -> dict[str, Any]:
        tables = [
            "complaints",
            "complaint_timeline",
            "works",
            "schemes",
            "notices",
            "certificate_applications",
            "document_sign_requests",
            "financial_transactions",
            "waste_schedules",
            "gram_sabha_meetings",
            "citizen_accounts",
            "profiles",
            "emergency_services",
            "sms_logs",
            "utility_status",
            "panchayat_records_vault",
            "audit_logs",
            "tax_assessments",
            "sync_queue",
        ]
        by_table: dict[str, int] = {}
        for tbl in tables:
            row = self.db.query_one(f"SELECT COUNT(*) AS cnt FROM {tbl}")
            by_table[tbl] = int(row["cnt"]) if row else 0

        docs = self.gather_all_documents()
        db_size = self.db.db_path.stat().st_size if self.db.db_path.exists() else 0
        export_files = len([p for p in EXPORTS_DIR.iterdir() if p.is_file()]) if EXPORTS_DIR.exists() else 0
        return {
            "by_table": by_table,
            "total_records": sum(by_table.values()),
            "total_documents": len(docs),
            "export_files": export_files,
            "db_size_kb": round(db_size / 1024.0, 1),
        }

    # ------------------------------------------------------------------
    # Tamper-Evident Complete Disaster-Recovery ZIP Archive
    # ------------------------------------------------------------------
    def create_complete_backup_zip(self, output_path: Path | str | None = None) -> tuple[Path, dict[str, Any]]:
        """Package SQLite hot backup + every CSV register + every attachment + SHA-256 manifest into a .zip."""
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = Path(output_path) if output_path else (EXPORTS_DIR / f"MaziGP_Full_Backup_{stamp}.zip")
        out.parent.mkdir(parents=True, exist_ok=True)

        manifest_files: list[dict[str, Any]] = []

        def _write_zip_bytes(zf: zipfile.ZipFile, arcname: str, data: bytes) -> None:
            zf.writestr(arcname, data)
            manifest_files.append({
                "path": arcname,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            })

        def _rows_to_csv_bytes(rows: list[dict[str, Any]], skip_cols: set[str] | None = None) -> bytes:
            buf = io.StringIO()
            if not rows:
                buf.write("No records\n")
                return buf.getvalue().encode("utf-8-sig")
            cols = [c for c in rows[0].keys() if not (skip_cols and c in skip_cols)]
            w = csv.writer(buf)
            w.writerow(cols)
            for row in rows:
                vals = []
                for c in cols:
                    v = row.get(c, "")
                    # Replace huge inline base64 strings inside CSV with filename hint so CSV opens cleanly in Excel
                    if isinstance(v, str) and v.startswith("data:") and len(v) > 250:
                        v = f"[Binary Embedded Data - {len(v)} chars - See documents/ folder in backup]"
                    vals.append(v)
                w.writerow(vals)
            return buf.getvalue().encode("utf-8-sig")

        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # 1. Crash-safe hot backup of entire SQLite database
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_db = Path(tmpdir) / "mazi_gp_backup.db"
                self.db.backup_to_file(tmp_db)
                _write_zip_bytes(zf, "database/mazi_gp_backup.db", tmp_db.read_bytes())

            # 2. All Register CSVs
            csv_specs: list[tuple[str, str, set[str] | None]] = [
                ("01_village_profile.csv", "SELECT * FROM village_profile", None),
                ("02_complaints.csv", "SELECT * FROM complaints ORDER BY created_at DESC", {"embedding_json"}),
                ("03_complaint_timeline.csv", "SELECT * FROM complaint_timeline ORDER BY created_at DESC", None),
                ("04_works_tenders.csv", "SELECT * FROM works ORDER BY created_at DESC", None),
                ("05_government_schemes.csv", "SELECT * FROM schemes ORDER BY created_at DESC", None),
                ("06_notices_broadcasts.csv", "SELECT * FROM notices ORDER BY created_at DESC", None),
                ("07_certificate_applications.csv", "SELECT * FROM certificate_applications ORDER BY applied_at DESC", {"issued_pdf_data_url"}),
                ("08_digital_esign_requests.csv", "SELECT * FROM document_sign_requests ORDER BY created_at DESC", {"original_doc_data_url", "signed_doc_data_url"}),
                ("09_financial_transactions.csv", "SELECT * FROM financial_transactions ORDER BY tx_date DESC", None),
                ("10_waste_schedules.csv", "SELECT * FROM waste_schedules ORDER BY ward ASC", None),
                ("11_gram_sabha_meetings.csv", "SELECT * FROM gram_sabha_meetings ORDER BY meeting_date DESC", None),
                ("12_citizen_accounts.csv", "SELECT * FROM citizen_accounts ORDER BY created_at DESC", {"password_hash", "photo_data_url"}),
                ("13_admin_staff_profiles.csv", "SELECT * FROM profiles ORDER BY full_name ASC", None),
                ("14_emergency_services.csv", "SELECT * FROM emergency_services ORDER BY category ASC", None),
                ("15_sms_audit_logs.csv", "SELECT * FROM sms_logs ORDER BY created_at DESC", None),
                ("16_utility_status.csv", "SELECT * FROM utility_status", None),
                ("17_office_register_vault.csv", "SELECT * FROM panchayat_records_vault ORDER BY created_at DESC", {"file_data_url"}),
                ("18_audit_logs.csv", "SELECT * FROM audit_logs ORDER BY created_at DESC", None),
                ("19_sync_queue.csv", "SELECT * FROM sync_queue ORDER BY id DESC", None),
                ("20_tax_assessments.csv", "SELECT * FROM tax_assessments ORDER BY property_no ASC", {"receipt_pdf_data_url"}),
            ]
            for fname, query, skip in csv_specs:
                rows = self.db.query_all(query)
                _write_zip_bytes(zf, f"registers_csv/{fname}", _rows_to_csv_bytes(rows, skip_cols=skip))

            # 3. Every Binary Document & Attachment categorized into folders
            cat_folders = {
                "Issued Certificates": "documents/01_Issued_Certificates",
                "Cert Supporting Proofs": "documents/02_Certificate_Proofs",
                "E-Sign Originals": "documents/03_ESign_Originals",
                "E-Sign Signed PDFs": "documents/04_ESign_Signed",
                "Complaint Evidence": "documents/05_Complaint_Photos",
                "Work Site Photos": "documents/06_Works_Photos",
                "Citizen Photos": "documents/07_Citizen_Photos",
                "Office Register Uploads": "documents/08_Office_Register_Uploads",
                "Issued Tax Receipts": "documents/09_Tax_Receipts",
            }
            used_names: set[str] = set()
            for idx, d in enumerate(self.gather_all_documents()):
                folder = cat_folders.get(d["category"])
                if not folder:
                    continue
                raw, ext = _decode_data_url(d["src"])
                if not raw:
                    continue
                base = _safe_filename(f"{d['ref_no']}_{d['file_name']}", f"doc_{idx + 1}{ext}")
                if "." not in base:
                    base += ext
                arc = f"{folder}/{base}"
                if arc in used_names:
                    arc = f"{folder}/{idx + 1}_{base}"
                used_names.add(arc)
                _write_zip_bytes(zf, arc, raw)

            # 4. Tamper-evident Manifest
            vp = self.db.query_one("SELECT * FROM village_profile LIMIT 1") or {}
            manifest = {
                "created_at": datetime.now().isoformat(),
                "village": vp.get("village_name_en", "Awasari Khurd"),
                "inventory": self.get_complete_inventory_counts(),
                "archived_file_count": len(manifest_files),
                "files": manifest_files,
            }
            zf.writestr("MANIFEST_SHA256.json", json.dumps(manifest, indent=2, ensure_ascii=False))

        self.log_audit(
            action_type="BACKUP_ZIP_CREATED",
            module_name="Record Room",
            ref_id=out.name,
            actor_name="Admin Official",
            summary=f"Created complete backup {out.name} with {len(manifest_files)} archived files",
        )
        return out, manifest


def guess_mime_hint(path_or_url: str) -> str:
    if path_or_url.startswith("data:application/pdf") or path_or_url.lower().endswith(".pdf"):
        return "pdf"
    if path_or_url.startswith("data:image/"):
        return "image"
    mt, _ = mimetypes.guess_type(path_or_url)
    if mt and mt.startswith("image/"):
        return "image"
    return "other"
