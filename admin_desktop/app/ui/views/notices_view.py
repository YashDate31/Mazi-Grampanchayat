"""Module 9: Notices & Alerts Broadcast Hub (AI Marathi Drafter + Preview + SMS Resend)."""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabBar,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.db.repositories.complaint_repo import ComplaintRepository
from app.db.repositories.notice_repo import NoticeRepository
from app.i18n.translator import Translator
from app.services.ai.base import AIService
from app.services.sms.sms_service import SMSService
from app.ui.components.smooth_scroll import make_page_scroll, reset_table
from app.ui.components.status_badge import badge_cell


class SMSSimulatorDialog(QDialog):
    """Feature #7: Interactive 2-Way Keypad Phone SMS Simulator (₹0 Live Demo)."""

    def __init__(self, db, ai_service: AIService, sms_service: SMSService, on_new_complaint, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self.ai_service = ai_service
        self.sms_service = sms_service
        self.on_new_complaint = on_new_complaint
        self.setWindowTitle("2-Way Keypad Phone SMS Simulator (Pillar 4)")
        self.setMinimumWidth(520)

        root = QVBoxLayout(self)
        root.setSpacing(10)
        info = QLabel(
            "Simulate a villager using a ₹1,000 keypad phone (no smartphone / no internet) texting the Gram Panchayat SMS gateway."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color:#475569;font-size:12px;")
        root.addWidget(info)

        form = QFormLayout()
        self.phone_in = QLineEdit("+91 9876543210")
        self.sms_in = QLineEdit()
        self.sms_in.setPlaceholderText("Type: STATUS #GP2026-0487  |  YOJANA SHETKARI  |  TAKRAR Ward 4 pani band")
        form.addRow("Villager Phone:", self.phone_in)
        form.addRow("Incoming SMS:", self.sms_in)
        root.addLayout(form)

        quick_row = QHBoxLayout()
        for label, txt in (
            ("Check Ticket", "STATUS #GP2026-0487"),
            ("Find Scheme", "YOJANA SHETKARI"),
            ("File Complaint", "TAKRAR Ward 4 pani yet nahi"),
        ):
            b = QPushButton(label)
            b.setObjectName("SecondaryBtn")
            b.clicked.connect(lambda _=False, s=txt: self.sms_in.setText(s))
            quick_row.addWidget(b)
        root.addLayout(quick_row)

        send_btn = QPushButton("📲 Simulate Incoming SMS && Auto-Reply")
        send_btn.setObjectName("PrimaryBtn")
        send_btn.clicked.connect(self._process_sms)
        root.addWidget(send_btn)

        self.phone_screen = QLabel("Keypad Phone Screen:\nWaiting for SMS...")
        self.phone_screen.setWordWrap(True)
        self.phone_screen.setStyleSheet(
            "background:#0F172A; color:#86EFAC; font-family:Consolas, monospace; "
            "border-radius:10px; padding:14px; font-size:12.5px; min-height:110px;"
        )
        root.addWidget(self.phone_screen)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("SecondaryBtn")
        close_btn.clicked.connect(self.accept)
        root.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

    def _process_sms(self) -> None:
        raw = self.sms_in.text().strip()
        phone = self.phone_in.text().strip() or "+91 9876543210"
        if not raw:
            return
        self.sms_service.repo.insert_sms_log(phone, raw, "inbound_sms", "keypad_simulator", "received", direction="inbound")
        upper = raw.upper()

        if upper.startswith("STATUS"):
            import re
            m = re.search(r"(\d{4})", raw)
            ticket = m.group(1) if m else "0487"
            row = self.db.query_one("SELECT ticket_number, status, assigned_department FROM complaints WHERE ticket_number LIKE ?", (f"%{ticket}%",))
            if row:
                reply = f"माझी ग्रा.पं.: {row['ticket_number']} स्थिती '{row['status']}' ({row['assigned_department']})."
            else:
                reply = f"माझी ग्रा.पं.: तक्रार क्रमांक {ticket} सापडला नाही."
        elif upper.startswith("YOJANA"):
            rows = self.db.query_all("SELECT name_mr, benefit_amount_text FROM schemes WHERE is_active = 1 LIMIT 2")
            items = ", ".join(f"{r['name_mr']} ({r['benefit_amount_text']})" for r in rows)
            reply = f"माझी ग्रा.पं. योजना: {items}"[:160]
        else:
            # TAKRAR / general complaint via AI triage
            import re
            ward_m = re.search(r"(?:ward|वॉर्ड)\s*(\d+)", raw, flags=re.IGNORECASE)
            ward = int(ward_m.group(1)) if ward_m else 3
            triage = self.ai_service.triage_complaint(raw)
            comp_repo = ComplaintRepository(self.db)
            created = comp_repo.create({
                "citizen_name": "SMS Citizen",
                "citizen_phone": phone,
                "citizen_preferred_lang": "mr",
                "ward": ward,
                "location_text": f"Ward {ward} (via SMS)",
                "category": triage.category,
                "title": triage.english_summary[:60],
                "title_mr": triage.marathi_summary[:60],
                "description": raw,
                "description_mr": raw,
                "assigned_department": triage.assigned_department,
                "priority": triage.priority,
                "sla_days": triage.suggested_sla_days,
                "is_ai_triaged": True,
            }, actor_name="SMS Gateway")
            self.db.execute("UPDATE complaints SET source_channel = 'sms' WHERE id = ?", (created["id"],))
            reply = f"माझी ग्रा.पं.: तुमची तक्रार {created['ticket_number']} नोंदवली ({triage.assigned_department})."
            self.on_new_complaint()

        self.sms_service._dispatch(phone, reply, "inbound_reply", None, None)
        self.phone_screen.setText(f"[INCOMING -> GP]: {raw}\n\n[AUTO-REPLY -> {phone}]:\n{reply}")


class CreateNoticeDialog(QDialog):
    def __init__(self, ai_service: AIService, parent=None) -> None:
        super().__init__(parent)
        self.ai_service = ai_service
        self.setWindowTitle("Create Notice & SMS Broadcast")
        self.setMinimumWidth(540)

        root = QVBoxLayout(self)
        root.setSpacing(10)

        ai_box = QHBoxLayout()
        self.rough_in = QLineEdit()
        self.rough_in.setPlaceholderText("1-line rough note (e.g. 'water off tomorrow 8 to 12 ward 3 pipe repair')")
        self.cat_in = QComboBox()
        self.cat_in.addItems(["Water Supply", "Gram Sabha", "Health", "Tax", "General"])
        ai_btn = QPushButton("✨ AI Draft Marathi && SMS")
        ai_btn.setObjectName("AiBtn")
        ai_btn.clicked.connect(self._ai_draft)
        ai_box.addWidget(self.rough_in, 2)
        ai_box.addWidget(self.cat_in, 1)
        ai_box.addWidget(ai_btn)
        root.addLayout(ai_box)

        form = QFormLayout()
        self.title_en = QLineEdit()
        self.title_mr = QLineEdit()
        self.body_en = QTextEdit()
        self.body_en.setFixedHeight(60)
        self.body_mr = QTextEdit()
        self.body_mr.setFixedHeight(60)
        self.sms_mr = QLineEdit()
        self.sms_mr.setMaxLength(160)
        self.sms_mr.setPlaceholderText("Compact <=160 char Marathi SMS")
        self.audience = QComboBox()
        self.audience.addItems(["All Villagers", "Ward 1", "Ward 2", "Ward 3", "Ward 4", "Ward 5", "Ward 6"])
        self.channel = QComboBox()
        self.channel.addItems(["Both", "Portal", "SMS", "WhatsApp"])
        self.urgent = QCheckBox("Mark as Urgent Alert (highlighted on Villager Home)")

        form.addRow("Title (English) *:", self.title_en)
        form.addRow("Title (मराठी) *:", self.title_mr)
        form.addRow("Message (English):", self.body_en)
        form.addRow("Message (मराठी) *:", self.body_mr)
        form.addRow("SMS Text (<=160c):", self.sms_mr)
        form.addRow("Target Audience:", self.audience)
        form.addRow("Channel:", self.channel)
        form.addRow("", self.urgent)
        root.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.setObjectName("SecondaryBtn")
        cancel.clicked.connect(self.reject)
        send = QPushButton("Publish && Broadcast")
        send.setObjectName("PrimaryBtn")
        send.clicked.connect(self._validate)
        btns.addWidget(cancel)
        btns.addWidget(send)
        root.addLayout(btns)

    def _ai_draft(self) -> None:
        note = self.rough_in.text().strip()
        if not note:
            QMessageBox.information(self, "Enter Note", "Enter a short 1-line note for AI to draft.")
            return
        draft = self.ai_service.draft_marathi_notice(note, self.cat_in.currentText())
        self.title_en.setText(draft.title_en)
        self.title_mr.setText(draft.title_mr)
        self.body_en.setPlainText(draft.body_en)
        self.body_mr.setPlainText(draft.body_mr)
        self.sms_mr.setText(draft.sms_text_mr)

    def _validate(self) -> None:
        if not self.title_en.text().strip() or not self.body_mr.toPlainText().strip():
            QMessageBox.warning(self, "Required", "English title and Marathi message are required.")
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "title_en": self.title_en.text().strip(),
            "title_mr": self.title_mr.text().strip() or self.title_en.text().strip(),
            "body_en": self.body_en.toPlainText().strip() or self.title_en.text().strip(),
            "body_mr": self.body_mr.toPlainText().strip(),
            "sms_text_mr": self.sms_mr.text().strip() or self.body_mr.toPlainText().strip()[:160],
            "category": self.cat_in.currentText(),
            "target_audience": self.audience.currentText(),
            "channel": self.channel.currentText(),
            "is_urgent": self.urgent.isChecked(),
            "status": "Sent",
        }


class NoticePreviewDialog(QDialog):
    def __init__(self, row: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.resend_requested = False
        self.setWindowTitle(f"Notice Details — {row['category']}")
        self.setMinimumWidth(480)
        root = QVBoxLayout(self)
        root.setSpacing(10)
        root.addWidget(QLabel(f"<b>English:</b> {row['title_en']}<br>{row['body_en']}"))
        mr_box = QLabel(f"<b>मराठी:</b> {row['title_mr']}<br>{row['body_mr']}")
        mr_box.setWordWrap(True)
        mr_box.setStyleSheet("background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:10px;")
        root.addWidget(mr_box)
        sms_box = QLabel(f"<b>SMS Payload:</b> {row.get('sms_text_mr') or '-'}")
        sms_box.setWordWrap(True)
        sms_box.setStyleSheet("background:#EFF6FF;color:#1E3A8A;border-radius:8px;padding:8px;font-size:12px;")
        root.addWidget(sms_box)

        btns = QHBoxLayout()
        resend = QPushButton("📲 Resend SMS Broadcast")
        resend.setObjectName("SecondaryBtn")
        resend.clicked.connect(self._resend)
        close = QPushButton("Close")
        close.setObjectName("PrimaryBtn")
        close.clicked.connect(self.reject)
        btns.addWidget(resend)
        btns.addStretch(1)
        btns.addWidget(close)
        root.addLayout(btns)

    def _resend(self) -> None:
        self.resend_requested = True
        self.accept()


class NoticesView(QWidget):
    def __init__(
        self,
        repo: NoticeRepository,
        ai_service: AIService,
        sms_service: SMSService,
        translator: Translator,
        notify_cb: Callable[[str, str], None],
        on_data_changed: Callable[[], None],
    ) -> None:
        super().__init__()
        self.repo = repo
        self.ai_service = ai_service
        self.sms_service = sms_service
        self.translator = translator
        self.notify_cb = notify_cb
        self.on_data_changed = on_data_changed
        self._channel_filter = "All"

        root = make_page_scroll(self)

        crumb = QLabel("🏠 Dashboard  ›  Notices & Alerts")
        crumb.setObjectName("Breadcrumb")
        root.addWidget(crumb)

        hdr = QHBoxLayout()
        col = QVBoxLayout()
        self.title_lbl = QLabel(self.translator.tr("notices_title"))
        self.title_lbl.setObjectName("PageTitle")
        self.sub_lbl = QLabel(self.translator.tr("notices_subtitle"))
        self.sub_lbl.setObjectName("PageSubtitle")
        col.addWidget(self.title_lbl)
        col.addWidget(self.sub_lbl)
        hdr.addLayout(col, 1)

        self.sim_btn = QPushButton("📱 2-Way SMS Simulator")
        self.sim_btn.setObjectName("SecondaryBtn")
        self.sim_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sim_btn.clicked.connect(self._open_sms_simulator)

        self.create_btn = QPushButton(self.translator.tr("create_notice"))
        self.create_btn.setObjectName("PrimaryBtn")
        self.create_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.create_btn.clicked.connect(self._create_notice)
        hdr.addWidget(self.sim_btn)
        hdr.addWidget(self.create_btn)
        root.addLayout(hdr)

        self.tabs = QTabBar()
        self.tabs.addTab("All Notices")
        self.tabs.addTab("SMS Alerts")
        self.tabs.addTab("WhatsApp Queue")
        self.tabs.currentChanged.connect(self._on_tab)
        root.addWidget(self.tabs)

        self.table = QTableWidget(0, 7)
        self.table.setMinimumHeight(380)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels(["Title", "Category", "Channel", "Target Audience", "Date", "Status", "Action"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 115)
        self.table.setColumnWidth(2, 100)
        self.table.setColumnWidth(3, 125)
        self.table.setColumnWidth(4, 105)
        self.table.setColumnWidth(5, 110)
        self.table.setColumnWidth(6, 116)
        root.addWidget(self.table, 1)

        self.translator.language_changed.connect(self.retranslate)
        self.refresh()

    def _on_tab(self, idx: int) -> None:
        self._channel_filter = ("All", "SMS", "WhatsApp")[idx]
        self.refresh()

    def refresh(self) -> None:
        rows = self.repo.list_all(self._channel_filter)
        is_mr = self.translator.lang == "mr"
        reset_table(self.table)
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            self.table.setRowHeight(i, 60)
            t = row["title_mr"] if is_mr else row["title_en"]
            b = (row["body_mr"] if is_mr else row["body_en"])[:60]
            lbl = QLabel(f"<b>{t}</b><br><span style='color:#64748B;font-size:11px;'>{b}...</span>")
            lbl.setWordWrap(True)
            lbl.setContentsMargins(4, 2, 4, 2)
            self.table.setCellWidget(i, 0, lbl)
            self.table.setItem(i, 1, QTableWidgetItem(row["category"]))
            self.table.setItem(i, 2, QTableWidgetItem(row["channel"]))
            self.table.setItem(i, 3, QTableWidgetItem(row["target_audience"]))
            self.table.setItem(i, 4, QTableWidgetItem((row.get("sent_at") or row["created_at"])[:10]))
            self.table.setCellWidget(i, 5, badge_cell(row["status"]))

            wrap = QWidget()
            wl = QHBoxLayout(wrap)
            wl.setContentsMargins(4, 4, 4, 4)
            wl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            vbtn = QPushButton("View")
            vbtn.setObjectName("SecondaryBtn")
            vbtn.clicked.connect(lambda _=False, r=row: self._preview(r))
            wl.addWidget(vbtn)
            self.table.setCellWidget(i, 6, wrap)

    def _preview(self, row: dict[str, Any]) -> None:
        dlg = NoticePreviewDialog(row, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.resend_requested:
            res = self.sms_service.broadcast_notice(
                row.get("sms_text_mr") or row["body_mr"],
                row["target_audience"],
                row["id"],
            )
            if res.success:
                self.notify_cb(f"SMS broadcast resent via {res.adapter_name}.", "success")
            else:
                self.notify_cb(f"SMS broadcast failed ({res.adapter_name}): {res.detail}", "warning")

    def _open_sms_simulator(self) -> None:
        dlg = SMSSimulatorDialog(self.repo.db, self.ai_service, self.sms_service, self.on_data_changed, self)
        dlg.exec()

    def _create_notice(self) -> None:
        dlg = CreateNoticeDialog(self.ai_service, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            data = dlg.get_data()
            notice = self.repo.create(data)
            sms_res = None
            if notice["channel"] in ("SMS", "Both"):
                sms_res = self.sms_service.broadcast_notice(
                    notice["sms_text_mr"] or notice["body_mr"],
                    notice["target_audience"],
                    notice["id"],
                )
            self.refresh()
            self.on_data_changed()
            if sms_res is not None and not sms_res.success:
                self.notify_cb(f"Notice '{notice['title_en']}' published, but SMS failed ({sms_res.adapter_name}): {sms_res.detail}", "warning")
            else:
                self.notify_cb(f"Notice '{notice['title_en']}' published ({notice['channel']}).", "success")

    def retranslate(self) -> None:
        self.title_lbl.setText(self.translator.tr("notices_title"))
        self.sub_lbl.setText(self.translator.tr("notices_subtitle"))
        self.create_btn.setText(self.translator.tr("create_notice"))
        self.refresh()
