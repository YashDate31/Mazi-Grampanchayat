"""Read-only analytics & AI Copilot data tools."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.sqlite_manager import SQLiteManager


class AnalyticsRepository:
    def __init__(self, db: SQLiteManager) -> None:
        self.db = db

    def dashboard_snapshot(self) -> dict[str, Any]:
        c_rows = self.db.query_all("SELECT status FROM complaints")
        c_counts = {"Total": len(c_rows), "Pending": 0, "In Progress": 0, "Resolved": 0, "Rejected": 0}
        for r in c_rows:
            c_counts[r["status"]] = c_counts.get(r["status"], 0) + 1

        cert_rows = self.db.query_all("SELECT status FROM certificate_applications")
        cert_counts = {"Total": len(cert_rows), "Pending": 0, "Approved": 0, "Rejected": 0}
        for r in cert_rows:
            cert_counts[r["status"]] = cert_counts.get(r["status"], 0) + 1

        scheme_rows = self.db.query_all("SELECT name_en, applications_count, is_active FROM schemes")
        active_schemes = sum(1 for s in scheme_rows if s["is_active"])

        work_rows = self.db.query_all("SELECT title_en, location_text, ward, progress_percent, status, estimated_cost, photo_urls_json FROM works")
        in_progress_works = sum(1 for w in work_rows if w["status"] == "In Progress")
        completed_works = sum(1 for w in work_rows if w["status"] == "Completed")
        delayed_works = sum(1 for w in work_rows if w["status"] == "Delayed")
        ongoing_works = in_progress_works + delayed_works

        meetings = self.db.query_all("SELECT meeting_type, is_past FROM gram_sabha_meetings WHERE is_past = 0")
        sabha_count = sum(1 for m in meetings if m["meeting_type"] == "Gram Sabha")
        committee_count = sum(1 for m in meetings if m["meeting_type"] != "Gram Sabha")

        fin_rows = self.db.query_all("SELECT tx_type, amount, category FROM financial_transactions")
        received = sum(float(f["amount"]) for f in fin_rows if f["tx_type"] == "income")
        spent = sum(float(f["amount"]) for f in fin_rows if f["tx_type"] == "expense")

        recent_complaints = self.db.query_all(
            "SELECT ticket_number, title, ward, citizen_name, created_at FROM complaints ORDER BY created_at DESC LIMIT 3"
        )
        recent_notices = self.db.query_all(
            "SELECT title_en, target_audience, created_at FROM notices ORDER BY created_at DESC LIMIT 2"
        )

        return {
            "complaints": c_counts,
            "certificates": cert_counts,
            "schemes": {"Total": len(scheme_rows), "Active": active_schemes, "Inactive": len(scheme_rows) - active_schemes, "items": scheme_rows},
            "works": {
                "Total": len(work_rows),
                "Ongoing": ongoing_works,
                "InProgress": in_progress_works,
                "Completed": completed_works,
                "Delayed": delayed_works,
                "items": work_rows,
            },
            "meetings_upcoming": len(meetings),
            "meetings_sabha": sabha_count,
            "meetings_committee": committee_count,
            "finance": {"received": received, "spent": spent, "balance": received - spent},
            "recent_complaints": recent_complaints,
            "recent_notices": recent_notices,
        }

    def db_change_token(self) -> str:
        """Fast scalar fingerprint to detect external writes (e.g. from Villager Web App)."""
        c = self.db.query_one("SELECT COUNT(*) AS n, COALESCE(MAX(updated_at), '') AS m FROM complaints") or {}
        cert = self.db.query_one("SELECT COUNT(*) AS n, COALESCE(MAX(updated_at), '') AS m FROM certificate_applications") or {}
        wrk = self.db.query_one("SELECT COALESCE(MAX(updated_at), '') AS m FROM works") or {}
        utl = self.db.query_one("SELECT COALESCE(MAX(updated_at), '') AS m FROM utility_status") or {}
        cit = self.db.query_one("SELECT COUNT(*) AS n, COALESCE(MAX(updated_at), '') AS m FROM citizen_accounts") or {}
        emg = self.db.query_one("SELECT COUNT(*) AS n, COALESCE(MAX(updated_at), '') AS m FROM emergency_services") or {}
        sig = self.db.query_one("SELECT COUNT(*) AS n, COALESCE(MAX(updated_at), '') AS m FROM document_sign_requests") or {}
        tax = self.db.query_one("SELECT COUNT(*) AS n, COALESCE(MAX(updated_at), '') AS m FROM tax_assessments") or {}
        vlt = self.db.query_one("SELECT COUNT(*) AS n, COALESCE(MAX(updated_at), '') AS m FROM panchayat_records_vault") or {}
        return (
            f"{c.get('n', 0)}:{c.get('m', '')}|{cert.get('n', 0)}:{cert.get('m', '')}|"
            f"{wrk.get('m', '')}|{utl.get('m', '')}|{cit.get('n', 0)}:{cit.get('m', '')}|"
            f"{emg.get('n', 0)}:{emg.get('m', '')}|{sig.get('n', 0)}:{sig.get('m', '')}|"
            f"{tax.get('n', 0)}:{tax.get('m', '')}|{vlt.get('n', 0)}:{vlt.get('m', '')}"
        )

    # --- Read-Only Tools for Admin AI Copilot ---
    def get_complaint_stats_by_ward(self, ward: int | None = None, status: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT ward, category, status, COUNT(*) AS count FROM complaints WHERE 1=1"
        params: list[Any] = []
        if ward is not None:
            sql += " AND ward = ?"
            params.append(ward)
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " GROUP BY ward, category, status ORDER BY ward ASC"
        return self.db.query_all(sql, tuple(params))

    def get_overdue_complaints(self) -> list[dict[str, Any]]:
        now_iso = datetime.now(timezone.utc).isoformat()
        return self.db.query_all(
            """
            SELECT ticket_number, title, ward, category, assigned_department, sla_deadline, status
            FROM complaints
            WHERE status IN ('Pending', 'In Progress') AND sla_deadline < ?
            ORDER BY sla_deadline ASC
            """,
            (now_iso,),
        )

    def get_delayed_or_costly_works(self, min_cost: float | None = None, status: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT work_code, title_en, ward, department, estimated_cost, progress_percent, status FROM works WHERE 1=1"
        params: list[Any] = []
        if min_cost is not None:
            sql += " AND estimated_cost >= ?"
            params.append(min_cost)
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY estimated_cost DESC"
        return self.db.query_all(sql, tuple(params))

    def get_financial_summary(self) -> dict[str, Any]:
        snap = self.dashboard_snapshot()["finance"]
        by_cat = self.db.query_all(
            "SELECT category, SUM(amount) AS total FROM financial_transactions WHERE tx_type = 'expense' GROUP BY category"
        )
        return {**snap, "expense_by_category": by_cat}
