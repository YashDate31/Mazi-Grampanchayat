"""Module 10: Comprehensive Reports, Categorized Registers & Digital Record Room (दप्तरखाना)."""

from __future__ import annotations

import base64
import csv
import mimetypes
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.config import EXPORTS_DIR
from app.db.repositories.analytics_repo import AnalyticsRepository
from app.db.repositories.complaint_repo import ComplaintRepository
from app.db.repositories.records_repo import VAULT_CATEGORIES, RecordsRepository, _decode_data_url
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.db.repositories.work_repo import WorkRepository
from app.i18n.translator import Translator
from app.services.ai.base import AIService
from app.services.pdf_service import PDFReportService
from app.ui.components.kpi_card import KpiCard
from app.ui.components.photo_lightbox import PhotoLightbox, pixmap_from_src
from app.ui.components.smooth_scroll import install_smooth_scrolling, make_page_scroll, reset_table


class DocumentPreviewDialog(QDialog):
    """Unified viewer for archived PDFs (multi-page via QPdfDocument), Images & Text/CSV records."""

    def __init__(self, doc_entry: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.doc_entry = doc_entry
        self.setWindowTitle(f"Record Preview — {doc_entry.get('file_name', 'Document')}")
        self.resize(740, 680)
        self._pdf_doc: QPdfDocument | None = None
        self._page_idx = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        meta = QLabel(
            f"<b>{doc_entry.get('title', 'Document')}</b>  |  "
            f"Ref: {doc_entry.get('ref_no', '—')}  |  "
            f"Category: {doc_entry.get('category', '—')}  |  "
            f"Size: {doc_entry.get('size_label', '—')}"
        )
        meta.setWordWrap(True)
        meta.setStyleSheet("color:#0F172A; background:#ECFDF5; border:1px solid #A7F3D0; border-radius:8px; padding:8px;")
        layout.addWidget(meta)

        self.viewer_stack_area = QVBoxLayout()
        layout.addLayout(self.viewer_stack_area, 1)

        src = str(doc_entry.get("src") or "")
        hint = str(doc_entry.get("mime_hint") or "")
        raw, _ = _decode_data_url(src)

        if hint == "pdf" and raw:
            self._tmp_pdf_path: Path | None = None
            import tempfile
            tf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
            tf.write(raw)
            tf.close()
            self._tmp_pdf_path = Path(tf.name)

            self._pdf_doc = QPdfDocument(self)
            err = self._pdf_doc.load(str(self._tmp_pdf_path))
            if err == QPdfDocument.Error.None_ and self._pdf_doc.pageCount() > 0:
                nav = QHBoxLayout()
                self.prev_btn = QPushButton("◀ Prev Page")
                self.prev_btn.setObjectName("SecondaryBtn")
                self.page_lbl = QLabel()
                self.next_btn = QPushButton("Next Page ▶")
                self.next_btn.setObjectName("SecondaryBtn")
                self.prev_btn.clicked.connect(lambda: self._goto_page(self._page_idx - 1))
                self.next_btn.clicked.connect(lambda: self._goto_page(self._page_idx + 1))
                nav.addWidget(self.prev_btn)
                nav.addWidget(self.page_lbl, 1, Qt.AlignmentFlag.AlignCenter)
                nav.addWidget(self.next_btn)
                self.viewer_stack_area.addLayout(nav)

                self.img_lbl = QLabel()
                self.img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.img_lbl.setStyleSheet("background:#F1F5F9; border:1px solid #CBD5E1; border-radius:8px;")
                self.viewer_stack_area.addWidget(self.img_lbl, 1)
                self._goto_page(0)
            else:
                self.viewer_stack_area.addWidget(QLabel("Could not decode PDF pages. Use 'Save Copy' to open externally."))
        elif hint == "image" or src.startswith("data:image/"):
            pix = pixmap_from_src(src)
            lbl = QLabel()
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("background:#F8FAFC; border:1px solid #E2E8F0; border-radius:8px;")
            if pix:
                lbl.setPixmap(pix.scaled(680, 500, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            else:
                lbl.setText("Image data unavailable or missing on disk.")
            self.viewer_stack_area.addWidget(lbl, 1)
        elif raw:
            tb = QTextBrowser()
            try:
                tb.setPlainText(raw.decode("utf-8", errors="replace")[:30000])
            except Exception:
                tb.setPlainText(f"Binary attachment ({len(raw)} bytes). Click 'Save Copy' to inspect.")
            self.viewer_stack_area.addWidget(tb, 1)
        else:
            info = QLabel("No binary file attached to this metadata entry (or supporting document checklist-only submission).")
            info.setAlignment(Qt.AlignmentFlag.AlignCenter)
            info.setWordWrap(True)
            info.setStyleSheet("color:#64748B; padding:24px;")
            self.viewer_stack_area.addWidget(info, 1)

        footer = QHBoxLayout()
        save_btn = QPushButton("💾 Save Copy...")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.clicked.connect(self._save_copy)
        close_btn = QPushButton("Close")
        close_btn.setObjectName("SecondaryBtn")
        close_btn.clicked.connect(self.accept)
        footer.addStretch(1)
        footer.addWidget(save_btn)
        footer.addWidget(close_btn)
        layout.addLayout(footer)

    def _goto_page(self, idx: int) -> None:
        if not self._pdf_doc:
            return
        total = self._pdf_doc.pageCount()
        self._page_idx = max(0, min(total - 1, idx))
        self.page_lbl.setText(f"Page {self._page_idx + 1} of {total}")
        self.prev_btn.setEnabled(self._page_idx > 0)
        self.next_btn.setEnabled(self._page_idx < total - 1)
        img = self._pdf_doc.render(self._page_idx, QSize(680, 510))
        self.img_lbl.setPixmap(QPixmap.fromImage(img))

    def _save_copy(self) -> None:
        raw, ext = _decode_data_url(str(self.doc_entry.get("src") or ""))
        if not raw:
            return
        default_name = str(self.doc_entry.get("file_name") or f"document{ext}")
        path, _ = QFileDialog.getSaveFileName(self, "Save Document Copy", str(EXPORTS_DIR / default_name))
        if path:
            Path(path).write_bytes(raw)


class AddOfficeRecordDialog(QDialog):
    """Archive any physical paper scan, Inward/Outward letter, GR, Receipt or Memo into SQLite Vault."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Log & Upload Office Register Document (आवक-जावक)")
        self.setMinimumWidth(520)
        self._file_name = ""
        self._file_data_url = ""

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        form = QFormLayout()
        self.cat_combo = QComboBox()
        self.cat_combo.addItems(VAULT_CATEGORIES)

        self.reg_no_in = QLineEdit()
        self.reg_no_in.setPlaceholderText("Leave blank for auto e.g. REG-2026-0001")

        self.title_in = QLineEdit()
        self.title_in.setPlaceholderText("e.g., Zilla Parishad Water Supply Circular / Tax Receipt")

        self.party_in = QLineEdit()
        self.party_in.setPlaceholderText("Sender / Recipient / Citizen / Office Name")

        self.ward_spin = QSpinBox()
        self.ward_spin.setRange(0, 20)
        self.ward_spin.setSpecialValueText("All / Office")

        self.date_in = QLineEdit(datetime.now().strftime("%Y-%m-%d"))

        self.desc_in = QTextEdit()
        self.desc_in.setMaximumHeight(80)
        self.desc_in.setPlaceholderText("Detailed subject, resolution no., voucher remarks, or filing note...")

        file_row = QHBoxLayout()
        self.file_lbl = QLabel("No file chosen (optional)")
        self.file_lbl.setStyleSheet("color:#475569; font-size:11.5px;")
        pick_btn = QPushButton("📎 Attach PDF / Image / Doc")
        pick_btn.setObjectName("SecondaryBtn")
        pick_btn.clicked.connect(self._pick_file)
        file_row.addWidget(self.file_lbl, 1)
        file_row.addWidget(pick_btn)

        form.addRow("Category *:", self.cat_combo)
        form.addRow("Register No:", self.reg_no_in)
        form.addRow("Title / Subject *:", self.title_in)
        form.addRow("Party / Office:", self.party_in)
        form.addRow("Ward:", self.ward_spin)
        form.addRow("Record Date:", self.date_in)
        form.addRow("Remarks:", self.desc_in)
        form.addRow("Attachment:", file_row)
        lay.addLayout(form)

        btns = QHBoxLayout()
        save_btn = QPushButton("🔒 Archive Permanently")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.clicked.connect(self._submit)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("SecondaryBtn")
        cancel_btn.clicked.connect(self.reject)
        btns.addStretch(1)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        lay.addLayout(btns)

    def _pick_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select File to Archive",
            "",
            "All Supported (*.pdf *.png *.jpg *.jpeg *.webp *.txt *.csv);;All Files (*.*)",
        )
        if not path:
            return
        p = Path(path)
        raw = p.read_bytes()
        mime, _ = mimetypes.guess_type(str(p))
        mime = mime or "application/octet-stream"
        self._file_name = p.name
        self._file_data_url = f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")
        self.file_lbl.setText(f"{p.name} ({len(raw) / 1024:.1f} KB)")

    def _submit(self) -> None:
        if not self.title_in.text().strip():
            self.title_in.setFocus()
            return
        self.accept()

    def payload(self) -> dict[str, Any]:
        return {
            "record_category": self.cat_combo.currentText(),
            "register_no": self.reg_no_in.text().strip(),
            "title": self.title_in.text().strip(),
            "party_name": self.party_in.text().strip(),
            "ward": self.ward_spin.value(),
            "record_date": self.date_in.text().strip() or datetime.now().strftime("%Y-%m-%d"),
            "description": self.desc_in.toPlainText().strip(),
            "file_name": self._file_name,
            "file_data_url": self._file_data_url,
            "created_by": "Grampanchayat Official",
        }


class ReportsView(QWidget):
    """6-Sub-Tab Categorized Reports, Registers & Zero-Loss Digital Record Room."""

    def __init__(
        self,
        analytics_repo: AnalyticsRepository,
        complaint_repo: ComplaintRepository,
        work_repo: WorkRepository,
        scaffold_repo: ScaffoldRepositories,
        ai_service: AIService,
        pdf_service: PDFReportService,
        notify_cb: Callable[[str, str], None],
        translator: Translator | None = None,
    ) -> None:
        super().__init__()
        self.analytics_repo = analytics_repo
        self.complaint_repo = complaint_repo
        self.work_repo = work_repo
        self.scaffold_repo = scaffold_repo
        self.records_repo = RecordsRepository(analytics_repo.db)
        self.ai_service = ai_service
        self.pdf_service = pdf_service
        self.notify_cb = notify_cb
        self.translator = translator
        self._last_brief: dict[str, Any] | None = None
        self._last_snapshot: dict[str, Any] | None = None

        root = make_page_scroll(self)

        self.crumb_lbl = QLabel("🏠 Dashboard  ›  Reports & Official Record Room (दप्तरखाना)")
        self.crumb_lbl.setObjectName("Breadcrumb")
        root.addWidget(self.crumb_lbl)

        hdr = QHBoxLayout()
        col = QVBoxLayout()
        self.title_lbl = QLabel("Reports, Categorized Registers & Digital Record Room")
        self.title_lbl.setObjectName("PageTitle")
        self.sub_lbl = QLabel("Complete zero-loss archive of every document, photo, register, SMS, transaction & minor office log.")
        self.sub_lbl.setObjectName("PageSubtitle")
        col.addWidget(self.title_lbl)
        col.addWidget(self.sub_lbl)
        hdr.addLayout(col, 1)

        self.backup_btn = QPushButton("📦 Full Backup (.ZIP)")
        backup_btn = self.backup_btn
        backup_btn.setObjectName("PrimaryBtn")
        backup_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        backup_btn.clicked.connect(self._create_full_backup)
        if self.translator:
            tr = self.translator
            def _retranslate(_lang: str = "") -> None:
                self.crumb_lbl.setText(tr.tr("reports_crumb"))
                self.title_lbl.setText(tr.tr("reports_title"))
                self.sub_lbl.setText(tr.tr("reports_subtitle"))
                self.backup_btn.setText(tr.tr("reports_backup"))
            tr.language_changed.connect(_retranslate)
            _retranslate()

        add_doc_btn = QPushButton("📥 + Upload Office Record")
        add_doc_btn.setObjectName("SecondaryBtn")
        add_doc_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_doc_btn.clicked.connect(self._open_add_office_record)

        refresh_btn = QPushButton("🔄 Refresh Vault")
        refresh_btn.setObjectName("SecondaryBtn")
        refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh_btn.clicked.connect(self.refresh)

        hdr.addWidget(add_doc_btn)
        hdr.addWidget(refresh_btn)
        hdr.addWidget(backup_btn)
        root.addLayout(hdr)

        self.sub_tabs = QTabWidget()
        self.sub_tabs.setDocumentMode(True)
        root.addWidget(self.sub_tabs, 1)

        self._build_overview_tab()
        self._build_vault_files_tab()
        self._build_office_register_tab()
        self._build_certs_esign_tab()
        self._build_operations_tab()
        self._build_audit_tab()

        self.sub_tabs.currentChanged.connect(lambda _: self._refresh_current_tab())
        install_smooth_scrolling(self)
        self.refresh()

    # ------------------------------------------------------------------
    # Helpers for building clean non-editable tables
    # ------------------------------------------------------------------
    @staticmethod
    def _configure_table(cols: list[str], min_h: int = 330) -> QTableWidget:
        tbl = QTableWidget(0, len(cols))
        tbl.setHorizontalHeaderLabels(cols)
        tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        tbl.setAlternatingRowColors(True)
        tbl.setShowGrid(False)
        tbl.verticalHeader().setVisible(False)
        tbl.setMinimumHeight(min_h)
        hdr = tbl.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        if cols:
            hdr.setStretchLastSection(True)
        return tbl

    def _export_table_csv(self, title: str, headers: list[str], rows: list[list[str]]) -> None:
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        safe = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in title)[:36].strip("_") or "Register"
        out = EXPORTS_DIR / f"{safe}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        with out.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(headers)
            for r in rows:
                w.writerow(r)
        self.records_repo.log_audit("CSV_EXPORTED", title, out.name, "Official", f"Exported {len(rows)} rows to {out.name}")
        self.notify_cb(f"Saved {len(rows)} rows -> {out.name}", "success")

    def _export_table_pdf(self, title: str, subtitle: str, headers: list[str], rows: list[list[str]]) -> None:
        vp = self.scaffold_repo.get_village_profile()
        out = self.pdf_service.export_master_register_pdf(
            village=vp,
            section_title=title,
            headers=headers,
            rows=rows,
            subtitle=subtitle,
        )
        self.records_repo.log_audit("REGISTER_PDF_EXPORTED", title, out.name, "Official", f"Printed {len(rows)} entries to {out.name}")
        self.notify_cb(f"Saved Register PDF -> {out.name}", "success")

    # ------------------------------------------------------------------
    # Sub-Tab 1: Overview, AI Monthly Brief & Full Disaster-Recovery Backup
    # ------------------------------------------------------------------
    def _build_overview_tab(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(12)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self.kpi_records = KpiCard("Total DB Records", "0", "Across all 18 tables", "#065F46", "reports", "#ECFDF5")
        self.kpi_docs = KpiCard("Vaulted Docs & Photos", "0", "PDFs, proofs, site photos", "#0F766E", "certificates", "#F0FDFA")
        self.kpi_certs = KpiCard("Certs & E-Sign", "0", "Applications & signed files", "#1D4ED8", "doc_signing", "#EFF6FF")
        self.kpi_sms = KpiCard("SMS & Audit Events", "0", "Sent alerts & timeline logs", "#B45309", "notices", "#FFFBEB")
        self.kpi_dbsize = KpiCard("Local DB + Exports", "0 KB", "Safe offline SQLite + ZIP", "#6D28D9", "settings", "#F5F3FF")
        for k in (self.kpi_records, self.kpi_docs, self.kpi_certs, self.kpi_sms, self.kpi_dbsize):
            kpi_row.addWidget(k)
        lay.addLayout(kpi_row)

        # Complete Table Inventory Card
        inv_card = QFrame()
        inv_card.setObjectName("Card")
        inv_lay = QVBoxLayout(inv_card)
        inv_lay.setContentsMargins(14, 12, 14, 12)
        inv_title = QLabel("📌 Complete Module-Wise Record Coverage (Zero Missing Records)")
        inv_title.setStyleSheet("font-weight:700; font-size:13px; color:#0F172A;")
        inv_lay.addWidget(inv_title)
        self.inv_grid = QGridLayout()
        self.inv_grid.setSpacing(8)
        inv_lay.addLayout(self.inv_grid)
        lay.addWidget(inv_card)

        # Quick Actions & Legacy CSV/Brief Export Bar
        btn_row = QHBoxLayout()
        gen_btn = QPushButton("✨ Generate AI Monthly Brief")
        gen_btn.setObjectName("AiBtn")
        gen_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        gen_btn.clicked.connect(self._generate_brief)

        pdf_btn = QPushButton("📄 Export Bilingual PDF")
        pdf_btn.setObjectName("PrimaryBtn")
        pdf_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        pdf_btn.clicked.connect(self._export_pdf)

        inv_pdf_btn = QPushButton("📋 Print Record Room Inventory PDF")
        inv_pdf_btn.setObjectName("SecondaryBtn")
        inv_pdf_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        inv_pdf_btn.clicked.connect(self._export_inventory_pdf)

        btn_row.addWidget(gen_btn)
        btn_row.addWidget(pdf_btn)
        btn_row.addWidget(inv_pdf_btn)
        for label, fn in (
            ("⬇️ Complaints CSV", self._export_complaints_csv),
            ("⬇️ Works CSV", self._export_works_csv),
            ("⬇️ Finance CSV", self._export_finance_csv),
        ):
            b = QPushButton(label)
            b.setObjectName("SecondaryBtn")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(fn)
            btn_row.addWidget(b)
        btn_row.addStretch(1)
        lay.addLayout(btn_row)

        preview_card = QFrame()
        preview_card.setObjectName("Card")
        p_lay = QVBoxLayout(preview_card)
        p_lay.setContentsMargins(14, 14, 14, 14)
        self.preview = QTextBrowser()
        self.preview.setMinimumHeight(230)
        self.preview.setHtml(
            "<p style='color:#475569;'>Click <b>✨ Generate AI Monthly Brief</b> for a bilingual Gram Sabha report, or click <b>📦 Full Backup (.ZIP)</b> above to archive every SQLite table, CSV register, and attached document with SHA-256 checksums.</p>"
        )
        p_lay.addWidget(self.preview)
        lay.addWidget(preview_card, 1)

        self.sub_tabs.addTab(tab, "📊 Overview & Brief")

    # ------------------------------------------------------------------
    # Sub-Tab 2: Master Document & Attachment Vault
    # ------------------------------------------------------------------
    def _build_vault_files_tab(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(10)

        flt = QHBoxLayout()
        self.vault_search = QLineEdit()
        self.vault_search.setPlaceholderText("Search by Ref No, Citizen Name, File Name, or SHA/Hash...")
        self.vault_search.textChanged.connect(self._refresh_vault_table)

        self.vault_cat = QComboBox()
        self.vault_cat.addItems([
            "All",
            "Issued Certificates",
            "Cert Supporting Proofs",
            "E-Sign Originals",
            "E-Sign Signed PDFs",
            "Complaint Evidence",
            "Work Site Photos",
            "Citizen Photos",
            "Office Register Uploads",
            "Saved Exports",
        ])
        self.vault_cat.currentIndexChanged.connect(self._refresh_vault_table)

        self.vault_count_lbl = QLabel("0 documents")
        self.vault_count_lbl.setStyleSheet("font-weight:700; color:#065F46;")

        flt.addWidget(self.vault_search, 2)
        flt.addWidget(self.vault_cat, 1)
        flt.addWidget(self.vault_count_lbl)
        lay.addLayout(flt)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(12, 12, 12, 12)
        self.vault_table = self._configure_table(
            ["Ref No", "Category", "Document / Title", "File Name", "Owner / Citizen", "Ward", "Date", "Status / Hash", "Size", "Actions"]
        )
        self.vault_table.horizontalHeader().setStretchLastSection(False)
        self.vault_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.vault_table.setColumnWidth(0, 115)
        self.vault_table.setColumnWidth(1, 145)
        self.vault_table.setColumnWidth(3, 155)
        self.vault_table.setColumnWidth(4, 135)
        self.vault_table.setColumnWidth(5, 76)
        self.vault_table.setColumnWidth(6, 95)
        self.vault_table.setColumnWidth(7, 115)
        self.vault_table.setColumnWidth(8, 72)
        self.vault_table.setColumnWidth(9, 178)
        c_lay.addWidget(self.vault_table)
        lay.addWidget(card, 1)

        self.sub_tabs.addTab(tab, "🗂️ Document & File Vault")

    # ------------------------------------------------------------------
    # Sub-Tab 3: Manual Office Register (Inward / Outward / GR / Memos)
    # ------------------------------------------------------------------
    def _build_office_register_tab(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(10)

        top = QHBoxLayout()
        self.off_search = QLineEdit()
        self.off_search.setPlaceholderText("Search Register No, Subject, Party, Remarks, File...")
        self.off_search.textChanged.connect(self._refresh_office_table)

        self.off_cat = QComboBox()
        self.off_cat.addItems(["All"] + VAULT_CATEGORIES)
        self.off_cat.currentIndexChanged.connect(self._refresh_office_table)

        add_btn = QPushButton("➕ Log && Upload Record")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._open_add_office_record)

        csv_btn = QPushButton("⬇️ Export CSV")
        csv_btn.setObjectName("SecondaryBtn")
        csv_btn.clicked.connect(self._export_office_csv)

        pdf_btn = QPushButton("📄 Print Register PDF")
        pdf_btn.setObjectName("SecondaryBtn")
        pdf_btn.clicked.connect(self._export_office_pdf)

        top.addWidget(self.off_search, 2)
        top.addWidget(self.off_cat, 1)
        top.addWidget(add_btn)
        top.addWidget(csv_btn)
        top.addWidget(pdf_btn)
        lay.addLayout(top)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(12, 12, 12, 12)
        self.office_table = self._configure_table(
            ["Register No", "Date", "Category", "Title / Subject", "Party / Office", "Attachment", "SHA-256", "State", "Actions"]
        )
        self.office_table.horizontalHeader().setStretchLastSection(False)
        self.office_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.office_table.setColumnWidth(0, 120)
        self.office_table.setColumnWidth(1, 95)
        self.office_table.setColumnWidth(2, 160)
        self.office_table.setColumnWidth(4, 140)
        self.office_table.setColumnWidth(5, 135)
        self.office_table.setColumnWidth(6, 125)
        self.office_table.setColumnWidth(7, 82)
        self.office_table.setColumnWidth(8, 178)
        c_lay.addWidget(self.office_table)
        lay.addWidget(card, 1)

        self.sub_tabs.addTab(tab, "📥 Office Register (आवक-जावक)")

    # ------------------------------------------------------------------
    # Sub-Tab 4: Certificates & Digital E-Sign Register
    # ------------------------------------------------------------------
    def _build_certs_esign_tab(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(10)

        top = QHBoxLayout()
        self.cert_search = QLineEdit()
        self.cert_search.setPlaceholderText("Search App/Ref No, Applicant Name, Certificate/Doc Type, QR Hash...")
        self.cert_search.textChanged.connect(self._refresh_certs_table)

        self.cert_kind = QComboBox()
        self.cert_kind.addItems(["All Records", "Certificates Only", "Digital E-Sign Only"])
        self.cert_kind.currentIndexChanged.connect(self._refresh_certs_table)

        self.cert_status = QComboBox()
        self.cert_status.addItems(["All", "Pending", "Approved", "Signed", "Rejected"])
        self.cert_status.currentIndexChanged.connect(self._refresh_certs_table)

        csv_btn = QPushButton("⬇️ Export CSV")
        csv_btn.setObjectName("SecondaryBtn")
        csv_btn.clicked.connect(self._export_certs_csv)

        pdf_btn = QPushButton("📄 Print Official Register PDF")
        pdf_btn.setObjectName("PrimaryBtn")
        pdf_btn.clicked.connect(self._export_certs_pdf)

        top.addWidget(self.cert_search, 2)
        top.addWidget(self.cert_kind)
        top.addWidget(self.cert_status)
        top.addWidget(csv_btn)
        top.addWidget(pdf_btn)
        lay.addLayout(top)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(12, 12, 12, 12)
        self.certs_table = self._configure_table(
            ["Kind", "Ref / App No", "Citizen / Applicant", "Document / Dakhla Type", "Docs & Proofs", "Status", "Verifier / Signer", "Hash / QR", "Date", "Preview"]
        )
        self.certs_table.horizontalHeader().setStretchLastSection(False)
        self.certs_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.certs_table.setColumnWidth(0, 95)
        self.certs_table.setColumnWidth(1, 118)
        self.certs_table.setColumnWidth(2, 155)
        self.certs_table.setColumnWidth(4, 155)
        self.certs_table.setColumnWidth(5, 95)
        self.certs_table.setColumnWidth(6, 125)
        self.certs_table.setColumnWidth(7, 130)
        self.certs_table.setColumnWidth(8, 95)
        self.certs_table.setColumnWidth(9, 118)
        c_lay.addWidget(self.certs_table)
        lay.addWidget(card, 1)

        self.sub_tabs.addTab(tab, "📜 Certificates & E-Sign")

    # ------------------------------------------------------------------
    # Sub-Tab 5: Works, Complaints, Timeline, Finance, Schemes & Gram Sabha
    # ------------------------------------------------------------------
    def _build_operations_tab(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(10)

        top = QHBoxLayout()
        self.ops_dataset = QComboBox()
        self.ops_dataset.addItems([
            "Complaints & Grievances",
            "Complaint Timeline & Officer Notes",
            "Public Works & Tenders",
            "Financial Ledger (Income & Expense)",
            "Government Schemes",
            "Gram Sabha & Meetings",
            "Sanitation Routes & Utilities",
        ])
        self.ops_dataset.currentIndexChanged.connect(self._refresh_ops_table)

        self.ops_search = QLineEdit()
        self.ops_search.setPlaceholderText("Filter current register...")
        self.ops_search.textChanged.connect(self._refresh_ops_table)

        self.ops_summary_lbl = QLabel("")
        self.ops_summary_lbl.setStyleSheet("font-weight:700; color:#065F46;")

        csv_btn = QPushButton("⬇️ Export CSV")
        csv_btn.setObjectName("SecondaryBtn")
        csv_btn.clicked.connect(self._export_ops_csv)

        pdf_btn = QPushButton("📄 Print Register PDF")
        pdf_btn.setObjectName("PrimaryBtn")
        pdf_btn.clicked.connect(self._export_ops_pdf)

        top.addWidget(self.ops_dataset, 1)
        top.addWidget(self.ops_search, 2)
        top.addWidget(self.ops_summary_lbl)
        top.addWidget(csv_btn)
        top.addWidget(pdf_btn)
        lay.addLayout(top)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(12, 12, 12, 12)
        self.ops_table = self._configure_table(["Column 1", "Column 2", "Column 3"])
        c_lay.addWidget(self.ops_table)
        lay.addWidget(card, 1)

        self.sub_tabs.addTab(tab, "🏛️ Works, Complaints & Finance")

    # ------------------------------------------------------------------
    # Sub-Tab 6: Citizens, Emergency, SMS & Chronological Audit Trail
    # ------------------------------------------------------------------
    def _build_audit_tab(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(10)

        top = QHBoxLayout()
        self.aud_dataset = QComboBox()
        self.aud_dataset.addItems([
            "Unified Chronological Audit Trail",
            "Registered Citizens & Voter Approvals",
            "Complete SMS Dispatch Log",
            "Staff & Emergency Directory",
            "Cloud Sync Queue",
        ])
        self.aud_dataset.currentIndexChanged.connect(self._refresh_audit_table)

        self.aud_search = QLineEdit()
        self.aud_search.setPlaceholderText("Search voter ID, phone, actor, summary, action...")
        self.aud_search.textChanged.connect(self._refresh_audit_table)

        self.aud_count_lbl = QLabel("")
        self.aud_count_lbl.setStyleSheet("font-weight:700; color:#065F46;")

        csv_btn = QPushButton("⬇️ Export CSV")
        csv_btn.setObjectName("SecondaryBtn")
        csv_btn.clicked.connect(self._export_aud_csv)

        pdf_btn = QPushButton("📄 Print Audit PDF")
        pdf_btn.setObjectName("PrimaryBtn")
        pdf_btn.clicked.connect(self._export_aud_pdf)

        top.addWidget(self.aud_dataset, 1)
        top.addWidget(self.aud_search, 2)
        top.addWidget(self.aud_count_lbl)
        top.addWidget(csv_btn)
        top.addWidget(pdf_btn)
        lay.addLayout(top)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(12, 12, 12, 12)
        self.aud_table = self._configure_table(["Timestamp", "Module", "Action", "Ref", "Actor", "Details"])
        c_lay.addWidget(self.aud_table)
        lay.addWidget(card, 1)

        self.sub_tabs.addTab(tab, "👥 Citizens, SMS & Audit Log")

    # ------------------------------------------------------------------
    # Refreshers
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        self._refresh_overview()
        self._refresh_current_tab()

    def _refresh_current_tab(self) -> None:
        idx = self.sub_tabs.currentIndex()
        if idx == 0:
            self._refresh_overview()
        elif idx == 1:
            self._refresh_vault_table()
        elif idx == 2:
            self._refresh_office_table()
        elif idx == 3:
            self._refresh_certs_table()
        elif idx == 4:
            self._refresh_ops_table()
        elif idx == 5:
            self._refresh_audit_table()

    def _refresh_overview(self) -> None:
        inv = self.records_repo.get_complete_inventory_counts()
        bt = inv["by_table"]
        self.kpi_records.update_data("Total DB Records", str(inv["total_records"]), f"Saved files on disk: {inv['export_files']}")
        self.kpi_docs.update_data("Vaulted Docs & Photos", str(inv["total_documents"]), "All PDFs, photos & uploads")
        self.kpi_certs.update_data(
            "Certs & E-Sign",
            str(bt["certificate_applications"] + bt["document_sign_requests"]),
            f"Certs: {bt['certificate_applications']} | E-Sign: {bt['document_sign_requests']}",
        )
        self.kpi_sms.update_data(
            "SMS & Audit Events",
            str(bt["sms_logs"] + bt["complaint_timeline"] + bt["audit_logs"]),
            f"SMS: {bt['sms_logs']} | Timeline: {bt['complaint_timeline']}",
        )
        self.kpi_dbsize.update_data("Local DB + Exports", f"{inv['db_size_kb']} KB", f"Sync pending: {bt['sync_queue']}")

        while self.inv_grid.count():
            item = self.inv_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        labels = [
            ("Complaints", bt["complaints"]),
            ("Timeline Logs", bt["complaint_timeline"]),
            ("Works & Tenders", bt["works"]),
            ("Schemes", bt["schemes"]),
            ("Notices", bt["notices"]),
            ("Certificates", bt["certificate_applications"]),
            ("E-Sign Desk", bt["document_sign_requests"]),
            ("Finance Ledger", bt["financial_transactions"]),
            ("Waste Routes", bt["waste_schedules"]),
            ("Gram Sabha", bt["gram_sabha_meetings"]),
            ("Citizens", bt["citizen_accounts"]),
            ("Staff Profiles", bt["profiles"]),
            ("Emergency", bt["emergency_services"]),
            ("SMS Logs", bt["sms_logs"]),
            ("Utilities", bt["utility_status"]),
            ("Office Vault", bt["panchayat_records_vault"]),
            ("Audit Trail", bt["audit_logs"]),
            ("Sync Queue", bt["sync_queue"]),
        ]
        for i, (name, cnt) in enumerate(labels):
            pill = QLabel(f"<b>{name}:</b> {cnt}")
            pill.setStyleSheet(
                "background:#F8FAFC; border:1px solid #E2E8F0; border-radius:6px; padding:6px 10px; font-size:11.5px; color:#1E293B;"
            )
            self.inv_grid.addWidget(pill, i // 6, i % 6)

    def _populate_generic_table(self, tbl: QTableWidget, headers: list[str], rows: list[list[str]]) -> None:
        reset_table(tbl)
        tbl.setColumnCount(len(headers))
        tbl.setHorizontalHeaderLabels(headers)
        tbl.setRowCount(len(rows))
        for i, row in enumerate(rows):
            tbl.setRowHeight(i, 40)
            for j, val in enumerate(row):
                tbl.setItem(i, j, QTableWidgetItem(str(val or "")))

    def _refresh_vault_table(self) -> None:
        docs = self.records_repo.gather_all_documents(
            category=self.vault_cat.currentText(),
            search=self.vault_search.text(),
        )
        self.vault_count_lbl.setText(f"{len(docs)} documents")
        reset_table(self.vault_table)
        self.vault_table.setRowCount(len(docs))
        for i, d in enumerate(docs):
            self.vault_table.setRowHeight(i, 44)
            vals = [
                d["ref_no"],
                d["category"],
                d["title"],
                d["file_name"],
                d["owner_name"],
                d["ward"],
                d["date"],
                d["sha_or_status"],
                d["size_label"],
            ]
            for j, v in enumerate(vals):
                self.vault_table.setItem(i, j, QTableWidgetItem(str(v)))

            act_w = QWidget()
            act_l = QHBoxLayout(act_w)
            act_l.setContentsMargins(4, 2, 4, 2)
            act_l.setSpacing(4)
            prev_btn = QPushButton("👁️ Preview")
            prev_btn.setObjectName("SecondaryBtn")
            prev_btn.clicked.connect(lambda _, entry=d: DocumentPreviewDialog(entry, self).exec())
            save_btn = QPushButton("💾 Save")
            save_btn.setObjectName("SecondaryBtn")
            save_btn.clicked.connect(lambda _, entry=d: self._quick_save_doc(entry))
            act_l.addWidget(prev_btn)
            act_l.addWidget(save_btn)
            self.vault_table.setCellWidget(i, 9, act_w)

    def _quick_save_doc(self, entry: dict[str, Any]) -> None:
        raw, ext = _decode_data_url(str(entry.get("src") or ""))
        if not raw:
            self.notify_cb("No binary attachment payload inside this entry.", "info")
            return
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        fname = str(entry.get("file_name") or f"{entry.get('ref_no', 'doc')}{ext}")
        path, _ = QFileDialog.getSaveFileName(self, "Save Document Copy", str(EXPORTS_DIR / fname))
        if path:
            Path(path).write_bytes(raw)
            self.notify_cb(f"Saved copy to {Path(path).name}", "success")

    def _refresh_office_table(self) -> None:
        rows = self.records_repo.list_vault_records(
            category=self.off_cat.currentText(),
            search=self.off_search.text(),
        )
        reset_table(self.office_table)
        self.office_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.office_table.setRowHeight(i, 44)
            state = "Archived" if int(r.get("is_archived", 0)) else "Active"
            vals = [
                r["register_no"],
                r["record_date"],
                r["record_category"],
                r["title"],
                r.get("party_name") or "—",
                r.get("file_name") or "Metadata Only",
                r.get("sha256_hash") or "—",
                state,
            ]
            for j, v in enumerate(vals):
                self.office_table.setItem(i, j, QTableWidgetItem(str(v)))

            act_w = QWidget()
            act_l = QHBoxLayout(act_w)
            act_l.setContentsMargins(4, 2, 4, 2)
            act_l.setSpacing(4)
            entry = {
                "category": r["record_category"],
                "ref_no": r["register_no"],
                "title": r["title"],
                "file_name": r.get("file_name") or f"{r['register_no']}.txt",
                "src": r.get("file_data_url") or "",
                "mime_hint": "pdf" if str(r.get("file_name", "")).lower().endswith(".pdf") or str(r.get("file_data_url", "")).startswith("data:application/pdf") else "image",
                "size_label": "Vaulted",
            }
            p_btn = QPushButton("👁️ View")
            p_btn.setObjectName("SecondaryBtn")
            p_btn.clicked.connect(lambda _, e=entry: DocumentPreviewDialog(e, self).exec())
            arch_btn = QPushButton("Restore" if int(r.get("is_archived", 0)) else "🗄️ Archive")
            arch_btn.setObjectName("SecondaryBtn")
            arch_btn.clicked.connect(lambda _, rid=r["id"]: self._toggle_office_archive(rid))
            act_l.addWidget(p_btn)
            act_l.addWidget(arch_btn)
            self.office_table.setCellWidget(i, 8, act_w)

    def _toggle_office_archive(self, rid: str) -> None:
        self.records_repo.toggle_vault_archive(rid, actor="Official")
        self._refresh_office_table()
        self._refresh_audit_table()
        self.notify_cb("Updated office register archive flag (zero deletion policy).", "info")

    def _get_certs_esign_rows(self) -> tuple[list[dict[str, Any]], list[list[str]]]:
        kind = self.cert_kind.currentText()
        status = self.cert_status.currentText()
        q = self.cert_search.text().strip().lower()

        items: list[dict[str, Any]] = []
        if kind in ("All Records", "Certificates Only"):
            for c in self.scaffold_repo.list_certificates():
                uploads = c.get("uploaded_docs") or []
                checklist = c.get("docs") or []
                doc_txt = f"{len(uploads)} uploaded | Checklist: {', '.join(checklist) if checklist else '—'}"
                items.append({
                    "kind": "Certificate",
                    "ref": c["application_no"],
                    "citizen": f"{c['applicant_name']} (W{c.get('ward') or 1})",
                    "title": c["certificate_type"],
                    "docs": doc_txt,
                    "status": c["status"],
                    "signer": c.get("verified_by") or "—",
                    "hash": c.get("issued_qr_token") or "—",
                    "date": str(c.get("signed_at") or c["applied_at"])[:10],
                    "preview_src": c.get("issued_pdf_data_url") or (uploads[0].get("data_url") if uploads else ""),
                    "preview_name": f"Certificate_{c['application_no']}.pdf",
                    "mime_hint": "pdf" if c.get("issued_pdf_data_url") else "image",
                })
        if kind in ("All Records", "Digital E-Sign Only"):
            for s in self.scaffold_repo.list_sign_requests():
                items.append({
                    "kind": "E-Sign Doc",
                    "ref": s["request_no"],
                    "citizen": f"{s['citizen_name']} (W{s.get('ward') or 1})",
                    "title": f"{s['document_title']} ({s['signatory_role']})",
                    "docs": s.get("original_doc_name") or "Upload",
                    "status": s["status"],
                    "signer": s.get("signed_by_name") or s["signatory_role"],
                    "hash": s.get("signature_hash") or "—",
                    "date": str(s["updated_at"])[:10],
                    "preview_src": s.get("signed_doc_data_url") or s.get("original_doc_data_url") or "",
                    "preview_name": f"Signed_{s['request_no']}.pdf",
                    "mime_hint": "pdf" if str(s.get("signed_doc_data_url") or s.get("original_doc_data_url") or "").startswith("data:application/pdf") else "image",
                })

        if status != "All":
            items = [it for it in items if it["status"] == status]
        if q:
            items = [
                it for it in items
                if q in it["ref"].lower()
                or q in it["citizen"].lower()
                or q in it["title"].lower()
                or q in it["hash"].lower()
            ]
        table_rows = [
            [it["kind"], it["ref"], it["citizen"], it["title"], it["docs"], it["status"], it["signer"], it["hash"], it["date"]]
            for it in items
        ]
        return items, table_rows

    def _refresh_certs_table(self) -> None:
        items, table_rows = self._get_certs_esign_rows()
        reset_table(self.certs_table)
        self.certs_table.setRowCount(len(items))
        for i, (it, row) in enumerate(zip(items, table_rows)):
            self.certs_table.setRowHeight(i, 42)
            for j, v in enumerate(row):
                self.certs_table.setItem(i, j, QTableWidgetItem(str(v)))
            btn = QPushButton("👁️ Preview")
            btn.setObjectName("SecondaryBtn")
            entry = {
                "category": it["kind"],
                "ref_no": it["ref"],
                "title": it["title"],
                "file_name": it["preview_name"],
                "src": it["preview_src"],
                "mime_hint": it["mime_hint"],
                "size_label": "Verified",
            }
            btn.clicked.connect(lambda _, e=entry: DocumentPreviewDialog(e, self).exec())
            self.certs_table.setCellWidget(i, 9, btn)

    def _get_ops_data(self) -> tuple[str, list[str], list[list[str]], str]:
        choice = self.ops_dataset.currentText()
        q = self.ops_search.text().strip().lower()
        headers: list[str] = []
        rows: list[list[str]] = []
        summary = ""

        if choice == "Complaints & Grievances":
            headers = ["Ticket", "Citizen", "Ward", "Category", "Priority", "Status", "Dept", "Title", "SLA Deadline", "Notes"]
            for c in self.complaint_repo.list_all():
                rows.append([
                    c["ticket_number"], c["citizen_name"], f"Ward {c['ward']}", c["category"],
                    c["priority"], c["status"], c.get("assigned_department") or "—",
                    c["title"], str(c["sla_deadline"])[:10], c.get("resolution_notes") or "—",
                ])
        elif choice == "Complaint Timeline & Officer Notes":
            headers = ["Timestamp", "Ticket", "Status", "Stage", "Officer / Actor", "Detailed Note"]
            for r in self.analytics_repo.db.query_all(
                "SELECT ct.*, c.ticket_number FROM complaint_timeline ct LEFT JOIN complaints c ON c.id = ct.complaint_id ORDER BY ct.created_at DESC"
            ):
                rows.append([
                    r["created_at"][:19].replace("T", " "),
                    r.get("ticket_number") or "—",
                    r["status"],
                    r["stage_title_en"],
                    r["actor_name"],
                    r.get("note") or "—",
                ])
        elif choice == "Public Works & Tenders":
            headers = ["Code", "Work Title", "Ward", "Department", "Contractor", "Est. Cost", "Spent", "Progress", "Status", "End Date"]
            for w in self.work_repo.list_all():
                rows.append([
                    w["work_code"], w["title_en"], f"Ward {w['ward']}", w["department"],
                    w.get("contractor_name") or "—", f"Rs. {float(w['estimated_cost']):,.0f}",
                    f"Rs. {float(w['amount_spent']):,.0f}", f"{w['progress_percent']}%",
                    w["status"], w["expected_end_date"],
                ])
        elif choice == "Financial Ledger (Income & Expense)":
            headers = ["Date", "FY", "Type", "Category", "Title", "Amount (INR)", "Reference No"]
            inc, exp = 0.0, 0.0
            for f in self.scaffold_repo.list_finance():
                amt = float(f["amount"])
                if f["tx_type"] == "income":
                    inc += amt
                else:
                    exp += amt
                rows.append([
                    f["tx_date"], f.get("financial_year", "2026-27"), f["tx_type"].upper(),
                    f["category"], f["title"], f"{amt:,.2f}", f.get("reference_no") or "—",
                ])
            summary = f"Income: Rs. {inc:,.0f} | Expense: Rs. {exp:,.0f} | Balance: Rs. {inc - exp:,.0f}"
        elif choice == "Government Schemes":
            headers = ["Scheme (EN)", "Scheme (MR)", "Category", "Department", "Benefit", "Apps", "Status"]
            for s in self.analytics_repo.db.query_all("SELECT * FROM schemes ORDER BY created_at DESC"):
                rows.append([
                    s["name_en"], s["name_mr"], s["category"], s["department"],
                    s["benefit_amount_text"], str(s.get("applications_count", 0)),
                    "Active" if s.get("is_active") else "Inactive",
                ])
        else:  # Gram Sabha & Sanitation / Utilities
            headers = ["Type", "Date / Time", "Title / Area", "Ward / Venue", "Attendance / Worker", "Status / Resolutions"]
            for m in self.scaffold_repo.list_gram_sabha():
                rows.append([
                    m["meeting_type"], m["meeting_date"], m["title_en"], m.get("venue") or "GP Hall",
                    str(m.get("attendance_count", 0)), m.get("resolutions_summary") or ("Completed" if m.get("is_past") else "Scheduled"),
                ])
            for w in self.scaffold_repo.list_waste_schedules():
                rows.append([
                    "Waste Route", f"{w['schedule_date']} {w['collection_time']}", w["area_name"],
                    f"Ward {w['ward']}", f"{w['assigned_worker']} ({w.get('vehicle_number') or '—'})", w["status"],
                ])
            for u in self.scaffold_repo.list_utilities():
                rows.append([
                    "Utility Log", u["updated_at"][:16].replace("T", " "), u["label_en"],
                    "Village", "Utility Desk", f"{u['status']} — {u.get('detail_en') or ''}",
                ])

        if q:
            rows = [r for r in rows if any(q in str(cell).lower() for cell in r)]
        if not summary:
            summary = f"{len(rows)} records"
        return choice, headers, rows, summary

    def _refresh_ops_table(self) -> None:
        _, headers, rows, summary = self._get_ops_data()
        self.ops_summary_lbl.setText(summary)
        self._populate_generic_table(self.ops_table, headers, rows)

    def _get_aud_data(self) -> tuple[str, list[str], list[list[str]]]:
        choice = self.aud_dataset.currentText()
        q = self.aud_search.text().strip().lower()
        headers: list[str] = []
        rows: list[list[str]] = []

        if choice == "Unified Chronological Audit Trail":
            headers = ["Timestamp", "Module", "Action", "Ref ID", "Actor", "Activity Summary"]
            for ev in self.records_repo.list_audit_trail(search=q):
                rows.append([
                    str(ev["timestamp"])[:19].replace("T", " "),
                    ev["module"], ev["action"], ev["ref_id"], ev["actor"], ev["summary"],
                ])
            return choice, headers, rows

        if choice == "Registered Citizens & Voter Approvals":
            headers = ["Full Name", "Voter ID", "Ward", "Phone", "Status", "Reviewed By", "Reason / Notes", "Registered"]
            for c in self.scaffold_repo.list_citizen_accounts():
                rows.append([
                    c["full_name"], c["voter_id"], f"Ward {c.get('ward') or 1}", c.get("phone") or "—",
                    c["approval_status"], c.get("reviewed_by") or "—", c.get("rejection_reason") or "—",
                    str(c["created_at"])[:10],
                ])
        elif choice == "Complete SMS Dispatch Log":
            headers = ["Timestamp", "Phone / Audience", "Event Type", "Adapter", "Status", "Message Body"]
            for s in self.scaffold_repo.list_sms_logs():
                rows.append([
                    s["created_at"][:19].replace("T", " "), s["phone_number"], s["event_type"],
                    s["adapter_used"], s["delivery_status"], s["message_body"],
                ])
        elif choice == "Staff & Emergency Directory":
            headers = ["Type", "Name", "Category / Role", "Phone / Contact", "Ward / Dept", "Availability / Status"]
            for p in self.scaffold_repo.list_users():
                rows.append([
                    "Staff", p["full_name"], p["role"], p.get("phone") or "—",
                    f"Ward {p['ward']}" if p.get("ward") else (p.get("department") or "GP Office"),
                    "Active" if p.get("is_active") else "Inactive",
                ])
            for e in self.scaffold_repo.list_emergency_services():
                rows.append([
                    "Emergency", e["name_en"], e["category"], e["contact_number"],
                    f"Ward {e['ward']}" if e.get("ward") else "All", e["availability"],
                ])
        else:  # Cloud Sync Queue
            headers = ["ID", "Entity", "Entity ID", "Operation", "Status", "Retries", "Created At", "Last Error"]
            for sq in self.analytics_repo.db.query_all("SELECT * FROM sync_queue ORDER BY id DESC LIMIT 300"):
                rows.append([
                    str(sq["id"]), sq["entity_type"], sq["entity_id"], sq["operation"],
                    sq["status"], str(sq["retry_count"]), str(sq["created_at"])[:19].replace("T", " "),
                    sq.get("last_error") or "—",
                ])

        if q:
            rows = [r for r in rows if any(q in str(cell).lower() for cell in r)]
        return choice, headers, rows

    def _refresh_audit_table(self) -> None:
        _, headers, rows = self._get_aud_data()
        self.aud_count_lbl.setText(f"{len(rows)} entries")
        self._populate_generic_table(self.aud_table, headers, rows)

    # ------------------------------------------------------------------
    # Actions & Exports
    # ------------------------------------------------------------------
    def _open_add_office_record(self) -> None:
        dlg = AddOfficeRecordDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            rec = self.records_repo.add_vault_record(dlg.payload())
            self.refresh()
            self.notify_cb(f"Archived office record {rec.get('register_no', '')} (SHA {rec.get('sha256_hash', '')})", "success")

    def _create_full_backup(self) -> None:
        out, manifest = self.records_repo.create_complete_backup_zip()
        self.refresh()
        self.notify_cb(
            f"Full Backup ZIP saved: {out.name} ({manifest['archived_file_count']} files + SQLite + 19 CSVs)",
            "success",
        )

    def _export_inventory_pdf(self) -> None:
        inv = self.records_repo.get_complete_inventory_counts()
        rows = [[k, str(v)] for k, v in inv["by_table"].items()]
        rows.append(["TOTAL VAULTED ATTACHMENTS / FILES", str(inv["total_documents"])])
        rows.append(["TOTAL DATABASE RECORDS", str(inv["total_records"])])
        self._export_table_pdf(
            "Complete Grampanchayat Record Room Inventory",
            f"SQLite DB Size: {inv['db_size_kb']} KB | Exported Disk Files: {inv['export_files']}",
            ["Module / SQLite Table", "Verified Record Count"],
            rows,
        )

    def _export_office_csv(self) -> None:
        rows = self.records_repo.list_vault_records(self.off_cat.currentText(), self.off_search.text())
        data = [[r["register_no"], r["record_date"], r["record_category"], r["title"], r.get("party_name") or "", r.get("file_name") or "", r.get("sha256_hash") or "", "Archived" if r.get("is_archived") else "Active", r.get("description") or ""] for r in rows]
        self._export_table_csv("Office_Register_Aawak_Jawak", ["Register No", "Date", "Category", "Title", "Party", "Attachment", "SHA-256", "State", "Description"], data)

    def _export_office_pdf(self) -> None:
        rows = self.records_repo.list_vault_records(self.off_cat.currentText(), self.off_search.text())
        data = [[r["register_no"], r["record_date"], r["record_category"], r["title"], r.get("party_name") or "—", r.get("file_name") or "—", r.get("sha256_hash") or "—"] for r in rows]
        self._export_table_pdf("Office Inward-Outward & Paper Register (आवक-जावक)", f"Filter: {self.off_cat.currentText()}", ["Reg No", "Date", "Category", "Subject", "Party", "File", "SHA-256"], data)

    def _export_certs_csv(self) -> None:
        _, table_rows = self._get_certs_esign_rows()
        self._export_table_csv("Certificates_and_ESign_Register", ["Kind", "Ref No", "Citizen", "Type", "Docs", "Status", "Signer", "Hash / QR", "Date"], table_rows)

    def _export_certs_pdf(self) -> None:
        _, table_rows = self._get_certs_esign_rows()
        self._export_table_pdf("Certificates & Digital E-Sign Register (दाखले व ई-स्वाक्षरी)", f"Filter: {self.cert_kind.currentText()} / {self.cert_status.currentText()}", ["Kind", "Ref No", "Citizen", "Document / Dakhla", "Proofs", "Status", "Signer", "Hash", "Date"], table_rows)

    def _export_ops_csv(self) -> None:
        choice, headers, rows, _ = self._get_ops_data()
        self._export_table_csv(choice, headers, rows)

    def _export_ops_pdf(self) -> None:
        choice, headers, rows, summary = self._get_ops_data()
        self._export_table_pdf(choice, summary, headers, rows)

    def _export_aud_csv(self) -> None:
        choice, headers, rows = self._get_aud_data()
        self._export_table_csv(choice, headers, rows)

    def _export_aud_pdf(self) -> None:
        choice, headers, rows = self._get_aud_data()
        self._export_table_pdf(choice, f"Entries: {len(rows)}", headers, rows)

    # ------------------------------------------------------------------
    # Preserved Monthly Brief & Quick CSV Methods
    # ------------------------------------------------------------------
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
        self.records_repo.log_audit("BRIEF_PDF_EXPORTED", "Overview & Brief", out.name, "Official", f"Exported Monthly Brief {out.name}")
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
