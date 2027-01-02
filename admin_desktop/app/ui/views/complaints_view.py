"""Module 2: Complaints Management View (AI Triage, Dup Check, SLA Countdown, Pagination, Auto-SMS)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.db.models import UserSession
from app.db.repositories.complaint_repo import ComplaintRepository
from app.i18n.translator import Translator
from app.services.ai.base import AIService
from app.services.sms.sms_service import SMSService
from app.ui.components.kpi_card import KpiCard
from app.ui.components.photo_lightbox import PhotoLightbox, pixmap_from_src
from app.ui.components.smooth_scroll import make_page_scroll, reset_table
from app.ui.components.status_badge import badge_cell


CATEGORIES = ["All", "Road", "Water Supply", "Street Light", "Sanitation", "Drainage", "Environment", "Animal Control", "Other"]
DEPARTMENTS = ["Electricity Dept.", "Water Dept.", "Road Dept.", "Sanitation Worker", "Gram Sevak", "Forestry Dept.", "Animal Control"]
STATUSES = ["All", "Pending", "In Progress", "Resolved", "Rejected"]


class NewComplaintDialog(QDialog):
    """Modal with AI Auto-Triage & Duplicate Complaint Detector."""

    def __init__(self, ai_service: AIService, parent=None) -> None:
        super().__init__(parent)
        self.ai_service = ai_service
        self.photo_path: str | None = None
        self.ai_payload: dict[str, Any] = {}
        self.setWindowTitle("New Complaint (Manual + AI Auto-Triage)")
        self.setMinimumWidth(520)

        root = QVBoxLayout(self)
        root.setSpacing(10)
        form = QFormLayout()

        self.name_in = QLineEdit()
        self.name_in.setPlaceholderText("e.g. Ramesh Jadhav")
        self.phone_in = QLineEdit()
        self.phone_in.setPlaceholderText("+91 9876543210")
        self.lang_in = QComboBox()
        self.lang_in.addItem("Marathi (मराठी)", "mr")
        self.lang_in.addItem("English", "en")

        self.ward_in = QSpinBox()
        self.ward_in.setRange(1, 10)
        self.ward_in.setValue(3)

        self.loc_in = QLineEdit()
        self.loc_in.setPlaceholderText("e.g. Near Hanuman Mandir, Ward 3")

        self.title_in = QLineEdit()
        self.title_in.setPlaceholderText("Short title (English or Marathi)")

        self.desc_in = QTextEdit()
        self.desc_in.setPlaceholderText("Describe problem in Marathi, Hinglish, or English...")
        self.desc_in.setFixedHeight(78)

        photo_row = QHBoxLayout()
        self.photo_lbl = QLabel("No photo selected")
        self.photo_lbl.setStyleSheet("color: #64748B; font-size: 11.5px;")
        pick_btn = QPushButton("Attach Photo")
        pick_btn.setObjectName("SecondaryBtn")
        pick_btn.clicked.connect(self._pick_photo)
        photo_row.addWidget(self.photo_lbl, 1)
        photo_row.addWidget(pick_btn)

        ai_row = QHBoxLayout()
        triage_btn = QPushButton("✨ AI Auto-Triage && Check Duplicates")
        triage_btn.setObjectName("AiBtn")
        triage_btn.clicked.connect(self._run_ai)
        ai_row.addWidget(triage_btn)

        self.dup_banner = QLabel()
        self.dup_banner.setVisible(False)
        self.dup_banner.setWordWrap(True)
        self.dup_banner.setStyleSheet(
            "background-color: #FEF3C7; color: #92400E; border: 1px solid #FDE68A; "
            "border-radius: 8px; padding: 8px; font-size: 12px;"
        )

        self.cat_in = QComboBox()
        self.cat_in.addItems(CATEGORIES[1:])
        self.dept_in = QComboBox()
        self.dept_in.addItems(DEPARTMENTS)
        self.prio_in = QComboBox()
        self.prio_in.addItems(["Low", "Medium", "High", "Urgent"])
        self.prio_in.setCurrentText("Medium")
        self.sla_in = QSpinBox()
        self.sla_in.setRange(1, 30)
        self.sla_in.setValue(3)

        form.addRow("Citizen Name *:", self.name_in)
        form.addRow("Phone *:", self.phone_in)
        form.addRow("SMS Language:", self.lang_in)
        form.addRow("Ward *:", self.ward_in)
        form.addRow("Location *:", self.loc_in)
        form.addRow("Title *:", self.title_in)
        form.addRow("Description *:", self.desc_in)
        form.addRow("Field Photo:", photo_row)
        root.addLayout(form)
        root.addLayout(ai_row)
        root.addWidget(self.dup_banner)

        ai_form = QFormLayout()
        ai_form.addRow("Category:", self.cat_in)
        ai_form.addRow("Assign Dept:", self.dept_in)
        ai_form.addRow("Priority:", self.prio_in)
        ai_form.addRow("SLA (Days):", self.sla_in)
        root.addLayout(ai_form)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("SecondaryBtn")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Submit Complaint && Send SMS")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.clicked.connect(self._validate_and_accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        root.addLayout(btns)

    def _pick_photo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Field Photo", "", "Images (*.png *.jpg *.jpeg)")
        if path:
            self.photo_path = path
            self.photo_lbl.setText(Path(path).name)

    def _run_ai(self) -> None:
        text = f"{self.title_in.text()} {self.desc_in.toPlainText()}".strip()
        if not text:
            QMessageBox.information(self, "Enter Description", "Please enter a complaint title or description first.")
            return

        triage = self.ai_service.triage_complaint(text, self.photo_path)
        self.cat_in.setCurrentText(triage.category)
        if triage.assigned_department in DEPARTMENTS:
            self.dept_in.setCurrentText(triage.assigned_department)
        self.prio_in.setCurrentText(triage.priority)
        self.sla_in.setValue(triage.suggested_sla_days)
        if not self.title_in.text().strip():
            self.title_in.setText(triage.english_summary[:65])

        self.ai_payload = {
            "ai_summary_en": triage.english_summary,
            "ai_summary_mr": triage.marathi_summary,
            "title_mr": triage.marathi_summary,
            "ai_reasoning": triage.ai_reasoning,
            "is_ai_triaged": True,
        }

        dups = self.ai_service.detect_duplicates(text, self.ward_in.value())
        if dups.has_potential_duplicate:
            lines = [f"• {m.ticket_number}: {m.title} ({int(m.similarity_score * 100)}% match, {m.status})" for m in dups.matches]
            self.dup_banner.setText("⚠️ Potential Duplicate Open Ticket(s) in Ward:\n" + "\n".join(lines))
            self.dup_banner.setStyleSheet("background-color:#FEF3C7;color:#92400E;border:1px solid #FDE68A;border-radius:8px;padding:8px;font-size:12px;")
            self.dup_banner.setVisible(True)
        else:
            self.dup_banner.setText(f"✅ AI Triaged ({triage.category} • {triage.priority} • {triage.suggested_sla_days}d SLA). No open duplicates found in Ward {self.ward_in.value()}.")
            self.dup_banner.setStyleSheet("background-color:#DCFCE7;color:#15803D;border-radius:8px;padding:8px;font-size:12px;")
            self.dup_banner.setVisible(True)

    def _validate_and_accept(self) -> None:
        if not self.name_in.text().strip() or not self.phone_in.text().strip() or not self.desc_in.toPlainText().strip():
            QMessageBox.warning(self, "Required Fields", "Citizen name, phone, and description are required.")
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "citizen_name": self.name_in.text().strip(),
            "citizen_phone": self.phone_in.text().strip(),
            "citizen_preferred_lang": self.lang_in.currentData(),
            "ward": self.ward_in.value(),
            "location_text": self.loc_in.text().strip() or f"Ward {self.ward_in.value()}",
            "category": self.cat_in.currentText(),
            "title": self.title_in.text().strip() or self.desc_in.toPlainText().strip()[:60],
            "description": self.desc_in.toPlainText().strip(),
            "photo_urls": [self.photo_path] if self.photo_path else [],
            "assigned_department": self.dept_in.currentText(),
            "priority": self.prio_in.currentText(),
            "sla_days": self.sla_in.value(),
            **self.ai_payload,
        }


class ComplaintDetailDialog(QDialog):
    """View complaint details, before/after proof photos, timeline, and update status/assignment."""

    def __init__(self, row: dict[str, Any], can_delete: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.row = row
        self.delete_requested = False
        self.after_photos = list(row.get("after_photo_urls") or [])
        self.setWindowTitle(f"Complaint {row['ticket_number']} — Details & Action")
        self.setMinimumWidth(560)

        root = QVBoxLayout(self)
        root.setSpacing(10)

        hdr = QLabel(f"<b>{row['ticket_number']}</b> • {row['title']}<br><span style='color:#64748B;'>{row.get('title_mr', '')}</span>")
        hdr.setWordWrap(True)
        hdr.setStyleSheet("font-size: 14px;")
        root.addWidget(hdr)

        meta = QLabel(
            f"Citizen: <b>{row['citizen_name']}</b> ({row['citizen_phone']}) | "
            f"Ward {row['ward']} — {row['location_text']}"
        )
        meta.setWordWrap(True)
        meta.setStyleSheet("font-size: 12px; color: #334155;")
        root.addWidget(meta)

        desc = QLabel(row["description"])
        desc.setWordWrap(True)
        desc.setStyleSheet("background:#F8FAFC; border:1px solid #E2E8F0; border-radius:8px; padding:10px; font-size:12.5px;")
        root.addWidget(desc)

        if row.get("ai_reasoning"):
            ai_box = QLabel(f"✨ <b>AI Summary (MR):</b> {row.get('ai_summary_mr', '')}<br><i>Reasoning: {row['ai_reasoning']}</i>")
            ai_box.setWordWrap(True)
            ai_box.setStyleSheet("background:#EFF6FF; color:#1E3A8A; border-radius:8px; padding:8px; font-size:12px;")
            root.addWidget(ai_box)

        # Before / After Photo Proof Strip
        photos = row.get("photo_urls") or []
        if photos or self.after_photos:
            ph_row = QHBoxLayout()
            if photos:
                pix = pixmap_from_src(photos[0])
                if pix:
                    b_col = QVBoxLayout()
                    b_col.addWidget(QLabel("<b>Before (Citizen):</b>"))
                    b_lbl = QLabel()
                    b_lbl.setPixmap(pix.scaled(190, 105, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                    b_lbl.setStyleSheet("border:1px solid #E2E8F0; border-radius:8px; padding:3px; background:#F8FAFC;")
                    b_col.addWidget(b_lbl)
                    ph_row.addLayout(b_col)
            if self.after_photos:
                apix = pixmap_from_src(self.after_photos[0])
                if apix:
                    a_col = QVBoxLayout()
                    a_col.addWidget(QLabel("<b>After (Official Proof):</b>"))
                    a_lbl = QLabel()
                    a_lbl.setPixmap(apix.scaled(190, 105, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                    a_lbl.setStyleSheet("border:1px solid #86EFAC; border-radius:8px; padding:3px; background:#F0FDF4;")
                    a_col.addWidget(a_lbl)
                    ph_row.addLayout(a_col)
            ph_row.addStretch(1)
            root.addLayout(ph_row)

        if row.get("citizen_verified") is not None:
            ver_ok = bool(row["citizen_verified"])
            v_lbl = QLabel(
                "✅ <b>Citizen Sign-Off:</b> Confirmed fixed by citizen"
                if ver_ok
                else "🔄 <b>Citizen Re-opened:</b> Citizen reported work incomplete!"
            )
            v_lbl.setStyleSheet(
                "background:#DCFCE7;color:#15803D;border-radius:8px;padding:7px;font-size:12px;"
                if ver_ok
                else "background:#FEE2E2;color:#B91C1C;border-radius:8px;padding:7px;font-size:12px;"
            )
            root.addWidget(v_lbl)

        if row.get("citizen_rating"):
            stars = "★" * int(row["citizen_rating"])
            fb = row.get("citizen_feedback") or "No written feedback"
            fb_box = QLabel(f"<b>Citizen Feedback:</b> {stars} ({row['citizen_rating']}/5) — {fb}")
            fb_box.setWordWrap(True)
            fb_box.setStyleSheet("background:#F0FDF4; color:#15803D; border-radius:8px; padding:8px; font-size:12px;")
            root.addWidget(fb_box)

        form = QFormLayout()
        self.status_in = QComboBox()
        self.status_in.addItems(STATUSES[1:])
        self.status_in.setCurrentText(row["status"])
        self.dept_in = QComboBox()
        self.dept_in.addItems(DEPARTMENTS)
        if row.get("assigned_department") in DEPARTMENTS:
            self.dept_in.setCurrentText(row["assigned_department"])
        self.prio_in = QComboBox()
        self.prio_in.addItems(["Low", "Medium", "High", "Urgent"])
        self.prio_in.setCurrentText(row["priority"])
        self.notes_in = QLineEdit(row.get("resolution_notes", ""))
        self.notes_in.setPlaceholderText("Resolution or assignment note...")

        after_row = QHBoxLayout()
        self.after_lbl = QLabel(f"{len(self.after_photos)} proof photo(s)" if self.after_photos else "No after-work photo")
        self.after_lbl.setStyleSheet("font-size:11.5px;color:#64748B;")
        after_btn = QPushButton("Attach After Proof")
        after_btn.setObjectName("SecondaryBtn")
        after_btn.clicked.connect(self._pick_after_photo)
        after_row.addWidget(self.after_lbl, 1)
        after_row.addWidget(after_btn)

        form.addRow("Status:", self.status_in)
        form.addRow("Assigned Dept:", self.dept_in)
        form.addRow("Priority:", self.prio_in)
        form.addRow("Official Note:", self.notes_in)
        form.addRow("After-Work Proof:", after_row)
        root.addLayout(form)

        if row.get("timeline"):
            root.addWidget(QLabel("<b>Timeline History:</b>"))
            for t in row["timeline"][-4:]:
                item = QLabel(f"• [{t['created_at'][:10]}] <b>{t['stage_title_en']}</b> ({t['stage_title_mr']}) — {t['note']}")
                item.setWordWrap(True)
                item.setStyleSheet("font-size: 11.5px; color: #475569;")
                root.addWidget(item)

        btns = QHBoxLayout()
        if can_delete:
            del_btn = QPushButton("Delete Ticket")
            del_btn.setStyleSheet("background:#FEE2E2;color:#B91C1C;border:1px solid #FCA5A5;border-radius:8px;padding:7px 12px;font-weight:600;")
            del_btn.clicked.connect(self._confirm_delete)
            btns.addWidget(del_btn)
        btns.addStretch(1)
        cancel = QPushButton("Close")
        cancel.setObjectName("SecondaryBtn")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Save Update && Send SMS")
        save.setObjectName("PrimaryBtn")
        save.clicked.connect(self.accept)
        btns.addWidget(cancel)
        btns.addWidget(save)
        root.addLayout(btns)

    def _pick_after_photo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select After-Work Proof Photo", "", "Images (*.png *.jpg *.jpeg)")
        if path:
            self.after_photos = [path]
            self.after_lbl.setText(Path(path).name)

    def _confirm_delete(self) -> None:
        reply = QMessageBox.question(
            self,
            "Delete Complaint",
            f"Remove complaint {self.row['ticket_number']} from records?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.delete_requested = True
            self.accept()


class ComplaintsView(QWidget):
    PAGE_SIZE = 7

    def __init__(
        self,
        repo: ComplaintRepository,
        ai_service: AIService,
        sms_service: SMSService,
        translator: Translator,
        session: UserSession,
        notify_cb: Callable[[str, str], None],
        on_data_changed: Callable[[], None],
    ) -> None:
        super().__init__()
        self.repo = repo
        self.ai_service = ai_service
        self.sms_service = sms_service
        self.translator = translator
        self.session = session
        self.notify_cb = notify_cb
        self.on_data_changed = on_data_changed
        self._page = 0

        root = make_page_scroll(self)

        crumb = QLabel("🏠 Dashboard  ›  Complaints")
        crumb.setObjectName("Breadcrumb")
        root.addWidget(crumb)

        hdr = QHBoxLayout()
        title_col = QVBoxLayout()
        self.title_lbl = QLabel(self.translator.tr("complaints_title"))
        self.title_lbl.setObjectName("PageTitle")
        self.sub_lbl = QLabel(self.translator.tr("complaints_subtitle"))
        self.sub_lbl.setObjectName("PageSubtitle")
        title_col.addWidget(self.title_lbl)
        title_col.addWidget(self.sub_lbl)
        hdr.addLayout(title_col, 1)

        self.new_btn = QPushButton(self.translator.tr("new_complaint"))
        self.new_btn.setObjectName("PrimaryBtn")
        self.new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_btn.clicked.connect(self._open_new_modal)
        hdr.addWidget(self.new_btn)
        root.addLayout(hdr)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self.kpi_total = KpiCard("Total Complaints", "0", "", "#475569", "complaints", "#F8FAFC")
        self.kpi_pend = KpiCard("Pending", "0", "", "#D97706", "complaints", "#FFFBEB")
        self.kpi_prog = KpiCard("In Progress", "0", "", "#2563EB", "complaints", "#F0F9FF")
        self.kpi_res = KpiCard("Resolved", "0", "", "#16A34A", "complaints", "#F0FDF4")
        self.kpi_rej = KpiCard("Rejected", "0", "", "#DC2626", "complaints", "#FFF5F5")
        for c in (self.kpi_total, self.kpi_pend, self.kpi_prog, self.kpi_res, self.kpi_rej):
            kpi_row.addWidget(c, 1)
        root.addLayout(kpi_row)

        filter_card = QFrame()
        filter_card.setObjectName("Card")
        f_lay = QHBoxLayout(filter_card)
        f_lay.setContentsMargins(12, 10, 12, 10)
        f_lay.setSpacing(10)

        self.search_in = QLineEdit()
        self.search_in.setPlaceholderText("Search by complaint ID, title, citizen name, phone...")
        self.search_in.textChanged.connect(self._reset_and_refresh)

        self.cat_combo = QComboBox()
        self.cat_combo.addItems(CATEGORIES)
        self.cat_combo.currentTextChanged.connect(self._reset_and_refresh)

        self.ward_combo = QComboBox()
        self.ward_combo.addItems(["All"] + [f"Ward {i}" for i in range(1, 7)])
        self.ward_combo.currentTextChanged.connect(self._reset_and_refresh)

        self.status_combo = QComboBox()
        self.status_combo.addItems(STATUSES)
        self.status_combo.currentTextChanged.connect(self._reset_and_refresh)

        f_lay.addWidget(self.search_in, 2)
        f_lay.addWidget(self.cat_combo, 1)
        f_lay.addWidget(self.ward_combo, 1)
        f_lay.addWidget(self.status_combo, 1)
        root.addWidget(filter_card)

        self.table = QTableWidget(0, 10)
        self.table.setMinimumHeight(420)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels([
            "Complaint ID", "Title / Description", "Category", "Ward",
            "Photo", "Submitted By", "SLA Deadline", "Status", "Assigned To", "Action",
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 108)
        self.table.setColumnWidth(2, 98)
        self.table.setColumnWidth(3, 68)
        self.table.setColumnWidth(4, 68)
        self.table.setColumnWidth(5, 140)
        self.table.setColumnWidth(6, 122)
        self.table.setColumnWidth(7, 108)
        self.table.setColumnWidth(8, 112)
        self.table.setColumnWidth(9, 114)
        root.addWidget(self.table, 1)

        # Pagination Footer
        pag_row = QHBoxLayout()
        self.pag_lbl = QLabel("Showing 0 to 0 of 0 complaints")
        self.pag_lbl.setStyleSheet("font-size: 12px; color: #64748B;")
        self.prev_btn = QPushButton("← Prev")
        self.prev_btn.setObjectName("SecondaryBtn")
        self.prev_btn.clicked.connect(lambda: self._change_page(-1))
        self.next_btn = QPushButton("Next →")
        self.next_btn.setObjectName("SecondaryBtn")
        self.next_btn.clicked.connect(lambda: self._change_page(1))
        pag_row.addWidget(self.pag_lbl)
        pag_row.addStretch(1)
        pag_row.addWidget(self.prev_btn)
        pag_row.addWidget(self.next_btn)
        root.addLayout(pag_row)

        self.translator.language_changed.connect(self.retranslate)
        self.refresh()

    def _reset_and_refresh(self) -> None:
        self._page = 0
        self.refresh()

    def _change_page(self, delta: int) -> None:
        self._page = max(0, self._page + delta)
        self.refresh()

    def apply_search(self, text: str) -> None:
        self.search_in.setText(text)

    def refresh(self) -> None:
        counts = self.repo.counts_summary()
        self.kpi_total.update_data("Total Complaints", str(counts["Total"]), "All time")
        self.kpi_pend.update_data("Pending", str(counts["Pending"]), "Needs action")
        self.kpi_prog.update_data("In Progress", str(counts["In Progress"]), "Assigned")
        self.kpi_res.update_data("Resolved", str(counts["Resolved"]), "Completed")
        self.kpi_rej.update_data("Rejected", str(counts["Rejected"]), "Closed")

        all_rows = self.repo.list_all(
            search=self.search_in.text(),
            category=self.cat_combo.currentText(),
            ward=self.ward_combo.currentText(),
            status=self.status_combo.currentText(),
        )
        total = len(all_rows)
        max_page = max(0, (total - 1) // self.PAGE_SIZE)
        self._page = min(self._page, max_page)
        start = self._page * self.PAGE_SIZE
        end = min(total, start + self.PAGE_SIZE)
        rows = all_rows[start:end]

        self.pag_lbl.setText(f"Showing {start + 1 if total else 0} to {end} of {total} complaints")
        self.prev_btn.setEnabled(self._page > 0)
        self.next_btn.setEnabled(end < total)

        is_mr = self.translator.lang == "mr"
        reset_table(self.table)
        self.table.setRowCount(len(rows))

        for i, row in enumerate(rows):
            self.table.setRowHeight(i, 70)
            self.table.setItem(i, 0, QTableWidgetItem(row["ticket_number"]))

            title_txt = row["title_mr"] if (is_mr and row.get("title_mr")) else row["title"]
            sub_txt = (row["description_mr"] if (is_mr and row.get("description_mr")) else row["description"])[:52]
            t_lbl = QLabel(f"<b>{title_txt}</b><br><span style='color:#64748B;font-size:11px;'>{sub_txt}...</span>")
            t_lbl.setWordWrap(True)
            t_lbl.setContentsMargins(4, 2, 4, 2)
            self.table.setCellWidget(i, 1, t_lbl)

            self.table.setItem(i, 2, QTableWidgetItem(row["category"]))
            self.table.setItem(i, 3, QTableWidgetItem(f"Ward {row['ward']}"))

            photos = row.get("photo_urls") or []
            pix = pixmap_from_src(photos[0]) if photos else None
            if pix:
                p_wrap = QWidget()
                p_lay = QHBoxLayout(p_wrap)
                p_lay.setContentsMargins(4, 4, 4, 4)
                p_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
                p_btn = QPushButton()
                p_btn.setFixedSize(56, 36)
                p_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                p_btn.setIcon(pix)
                p_btn.setIconSize(QSize(50, 32))
                p_btn.setStyleSheet("border:1px solid #CBD5E1; border-radius:6px; padding:1px; background:white;")
                p_btn.clicked.connect(lambda _=False, p=photos[0], tk=row["ticket_number"]: PhotoLightbox(p, tk, self).exec())
                p_lay.addWidget(p_btn)
                self.table.setCellWidget(i, 4, p_wrap)
            else:
                self.table.setItem(i, 4, QTableWidgetItem("—"))

            sub_lbl = QLabel(f"<b>{row['citizen_name']}</b><br><span style='color:#64748B;font-size:11px;'>{row['citizen_phone']}</span>")
            sub_lbl.setContentsMargins(4, 2, 4, 2)
            self.table.setCellWidget(i, 5, sub_lbl)

            sla_txt = self._format_sla(row)
            if row["is_overdue"]:
                self.table.setCellWidget(i, 6, badge_cell(sla_txt, "Overdue"))
            else:
                sla_lbl = QLabel(sla_txt)
                sla_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                sla_lbl.setStyleSheet("font-size:11.5px; color:#334155;")
                self.table.setCellWidget(i, 6, sla_lbl)

            self.table.setCellWidget(i, 7, badge_cell(row["status"]))
            self.table.setItem(i, 8, QTableWidgetItem(row.get("assigned_department") or "Unassigned"))

            act_wrap = QWidget()
            act_lay = QHBoxLayout(act_wrap)
            act_lay.setContentsMargins(4, 4, 4, 4)
            act_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            act_btn = QPushButton("View / Edit")
            act_btn.setObjectName("SecondaryBtn")
            act_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            act_btn.clicked.connect(lambda _=False, cid=row["id"]: self._open_detail(cid))
            act_lay.addWidget(act_btn)
            self.table.setCellWidget(i, 9, act_wrap)

    @staticmethod
    def _format_sla(row: dict[str, Any]) -> str:
        if row.get("status") in ("Resolved", "Rejected"):
            return "Closed"
        try:
            deadline = datetime.fromisoformat(row["sla_deadline"].replace("Z", "+00:00"))
            delta = (deadline - datetime.now(timezone.utc)).days
            if delta < 0:
                return f"OVERDUE ({abs(delta)}d)"
            return f"{delta}d left ({row['sla_deadline'][:10]})"
        except Exception:
            return row["sla_deadline"][:10]

    def _open_new_modal(self) -> None:
        dlg = NewComplaintDialog(self.ai_service, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            data = dlg.get_data()
            created = self.repo.create(data, actor_name=self.session.full_name)
            sms_res = self.sms_service.notify_complaint_created(
                phone=created["citizen_phone"],
                ticket_no=created["ticket_number"],
                department=created["assigned_department"],
                sla_date=created["sla_deadline"],
                lang=created.get("citizen_preferred_lang", "mr"),
                complaint_id=created["id"],
            )
            self.refresh()
            self.on_data_changed()
            if sms_res.success:
                self.notify_cb(
                    f"Complaint {created['ticket_number']} saved & SMS sent via {sms_res.adapter_name}.",
                    "success",
                )
            else:
                self.notify_cb(
                    f"Complaint {created['ticket_number']} saved, but SMS failed ({sms_res.adapter_name}): {sms_res.detail}",
                    "warning",
                )

    def _open_detail(self, complaint_id: str) -> None:
        row = self.repo.get_by_id(complaint_id)
        if not row:
            return
        can_delete = self.session.role in ("sarpanch", "gram_sevak", "admin")
        dlg = ComplaintDetailDialog(row, can_delete=can_delete, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            if dlg.delete_requested:
                self.repo.delete(complaint_id)
                self.refresh()
                self.on_data_changed()
                self.notify_cb(f"Complaint {row['ticket_number']} deleted.", "info")
                return
            updated = self.repo.update_status_or_assignment(
                complaint_id=complaint_id,
                status=dlg.status_in.currentText(),
                assigned_department=dlg.dept_in.currentText(),
                priority=dlg.prio_in.currentText(),
                resolution_notes=dlg.notes_in.text(),
                actor_name=self.session.full_name,
                after_photo_urls=dlg.after_photos,
            )
            sms_res = self.sms_service.notify_complaint_updated(
                phone=updated["citizen_phone"],
                ticket_no=updated["ticket_number"],
                status=updated["status"],
                department=updated["assigned_department"],
                lang=updated.get("citizen_preferred_lang", "mr"),
                complaint_id=updated["id"],
            )
            self.refresh()
            self.on_data_changed()
            if sms_res.success:
                self.notify_cb(
                    f"Updated {updated['ticket_number']} -> {updated['status']} | SMS sent ({sms_res.adapter_name})",
                    "success",
                )
            else:
                self.notify_cb(
                    f"Updated {updated['ticket_number']} -> {updated['status']}, but SMS failed ({sms_res.adapter_name}): {sms_res.detail}",
                    "warning",
                )

    def retranslate(self) -> None:
        self.title_lbl.setText(self.translator.tr("complaints_title"))
        self.sub_lbl.setText(self.translator.tr("complaints_subtitle"))
        self.new_btn.setText(self.translator.tr("new_complaint"))
        self.refresh()
