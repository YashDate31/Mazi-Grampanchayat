"""Module 10: Reports & Analytics (Complaints/Works/Finance CSV + AI Monthly Brief PDF)."""

from __future__ import annotations

import csv
from datetime import datetime
from typing import Any, Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from app.config import EXPORTS_DIR
from app.db.repositories.analytics_repo import AnalyticsRepository
from app.db.repositories.complaint_repo import ComplaintRepository
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.db.repositories.work_repo import WorkRepository
from app.services.ai.base import AIService
from app.services.pdf_service import PDFReportService


class ReportsView(QWidget):
    def __init__(
        self,
        analytics_repo: AnalyticsRepository,
        complaint_repo: ComplaintRepository,
        work_repo: WorkRepository,
        scaffold_repo: ScaffoldRepositories,
        ai_service: AIService,
        pdf_service: PDFReportService,
        notify_cb: Callable[[str, str], None],
    ) -> None:
        super().__init__()
        self.analytics_repo = analytics_repo
        self.complaint_repo = complaint_repo
        self.work_repo = work_repo
        self.scaffold_repo = scaffold_repo
        self.ai_service = ai_service
        self.pdf_service = pdf_service
        self.notify_cb = notify_cb
        self._last_brief: dict[str, Any] | None = None
        self._last_snapshot: dict[str, Any] | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 14)
        root.setSpacing(12)

        crumb = QLabel("🏠 Dashboard  ›  Reports & Analytics")
        crumb.setObjectName("Breadcrumb")
        root.addWidget(crumb)

        hdr = QHBoxLayout()
        col = QVBoxLayout()
        t = QLabel("Reports & Analytics")
        t.setObjectName("PageTitle")
        s = QLabel("Export bilingual Gram Sabha Executive Briefs (PDF) and CSV Registers (Complaints, Works, Funds)")
        s.setObjectName("PageSubtitle")
        col.addWidget(t)
        col.addWidget(s)
        hdr.addLayout(col, 1)

        gen_btn = QPushButton("✨ Generate AI Monthly Brief")
        gen_btn.setObjectName("AiBtn")
        gen_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        gen_btn.clicked.connect(self._generate_brief)

        pdf_btn = QPushButton("📄 Export Bilingual PDF")
        pdf_btn.setObjectName("PrimaryBtn")
        pdf_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        pdf_btn.clicked.connect(self._export_pdf)

        hdr.addWidget(gen_btn)
        hdr.addWidget(pdf_btn)
        root.addLayout(hdr)

        csv_row = QHBoxLayout()
        for label, fn in (
            ("⬇️ Complaints CSV", self._export_complaints_csv),
            ("⬇️ Works & Tenders CSV", self._export_works_csv),
            ("⬇️ Financial Ledger CSV", self._export_finance_csv),
        ):
            btn = QPushButton(label)
            btn.setObjectName("SecondaryBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(fn)
            csv_row.addWidget(btn)
        csv_row.addStretch(1)
        root.addLayout(csv_row)

        preview_card = QFrame()
        preview_card.setObjectName("Card")
        p_lay = QVBoxLayout(preview_card)
        p_lay.setContentsMargins(16, 16, 16, 16)
        self.preview = QTextBrowser()
        self.preview.setHtml(
            "<p style='color:#475569;'>Click <b>✨ Generate AI Monthly Brief</b> to summarize live complaints, overdue SLAs, public works, and fund balance in both English and Marathi.</p>"
        )
        p_lay.addWidget(self.preview)
        root.addWidget(preview_card, 1)

    def _generate_brief(self) -> None:
        snap = self.analytics_repo.dashboard_snapshot()
        brief = self.ai_service.generate_monthly_brief(snap).model_dump()
        self._last_brief = brief
        self._last_snapshot = snap

        highlights = "".join(f"<li>{h}</li>" for h in brief["key_highlights"])
        attention = "".join(f"<li>{a}</li>" for a in brief["overdue_attention_items"])
        recs = "".join(f"<li>{r}</li>" for r in brief["recommendations_mr"])
        self.preview.setHtml(
            f"<h2 style='color:#1B7F4C;'>Gram Sabha Monthly Executive Brief — {brief['period_label']}</h2>"
            f"<h3>Executive Summary (English)</h3><p>{brief['executive_summary_en']}</p>"
            f"<h3>कार्यकारी सारांश (मराठी)</h3><p>{brief['executive_summary_mr']}</p>"
            f"<h3>Key Highlights</h3><ul>{highlights}</ul>"
            f"<h3>Overdue & Attention Items</h3><ul>{attention}</ul>"
            f"<h3>शिफारसी (Recommendations)</h3><ul>{recs}</ul>"
        )
        self.notify_cb("AI Monthly Gram Sabha Brief generated.", "success")

    def _export_pdf(self) -> None:
        if not self._last_brief or not self._last_snapshot:
            self._generate_brief()
        assert self._last_brief and self._last_snapshot
        village = self.scaffold_repo.get_village_profile()
        out = self.pdf_service.export_monthly_brief(
            village_name=f"{village['village_name_en']} ({village['village_name_mr']})",
            brief=self._last_brief,
            snapshot=self._last_snapshot,
        )
        self.notify_cb(f"Saved PDF: {out.name} in exports/", "success")

    def _export_complaints_csv(self) -> None:
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        out = EXPORTS_DIR / f"Complaints_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        rows = self.complaint_repo.list_all()
        with out.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["Ticket", "Citizen", "Phone", "Ward", "Category", "Priority", "Status", "Department", "SLA Deadline", "Title"])
            for r in rows:
                writer.writerow([
                    r["ticket_number"], r["citizen_name"], r["citizen_phone"], r["ward"],
                    r["category"], r["priority"], r["status"], r["assigned_department"],
                    r["sla_deadline"][:10], r["title"],
                ])
        self.notify_cb(f"Exported {len(rows)} complaints to {out.name}", "success")

    def _export_works_csv(self) -> None:
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        out = EXPORTS_DIR / f"Works_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        rows = self.work_repo.list_all()
        with out.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["Code", "Title", "Ward", "Department", "Estimated Cost", "Spent", "Progress %", "Status"])
            for r in rows:
                writer.writerow([
                    r["work_code"], r["title_en"], r["ward"], r["department"],
                    r["estimated_cost"], r["amount_spent"], r["progress_percent"], r["status"],
                ])
        self.notify_cb(f"Exported {len(rows)} works to {out.name}", "success")

    def _export_finance_csv(self) -> None:
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        out = EXPORTS_DIR / f"Finance_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        rows = self.scaffold_repo.list_finance()
        with out.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["Date", "Type", "Category", "Title", "Amount", "Reference"])
            for r in rows:
                writer.writerow([r["tx_date"], r["tx_type"], r["category"], r["title"], r["amount"], r["reference_no"]])
        self.notify_cb(f"Exported {len(rows)} ledger entries to {out.name}", "success")
