"""Module 12: Settings (Village Profile, ₹0 SMS Adapter, AI & Sync Controls, SMS Audit Log)."""

from __future__ import annotations

from io import BytesIO
import socket
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import AppSettings
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.db.sqlite_manager import SQLiteManager
from app.i18n.translator import Translator
from app.services.ai.base import AIService
from app.services.sms.sms_service import SMSService
from app.ui.components.smooth_scroll import SmoothScrollArea


class SettingsView(QWidget):
    def __init__(
        self,
        settings: AppSettings,
        db: SQLiteManager,
        scaffold_repo: ScaffoldRepositories,
        ai_service: AIService,
        sms_service: SMSService,
        sync_cb: Callable[[], None],
        notify_cb: Callable[[str, str], None],
        translator: Translator | None = None,
    ) -> None:
        super().__init__()
        self.settings = settings
        self.db = db
        self.scaffold_repo = scaffold_repo
        self.ai_service = ai_service
        self.sms_service = sms_service
        self.sync_cb = sync_cb
        self.notify_cb = notify_cb
        self.translator = translator

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = SmoothScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        container = QWidget()
        root = QVBoxLayout(container)
        root.setContentsMargins(20, 14, 20, 20)
        root.setSpacing(12)
        scroll.setWidget(container)

        self.crumb_lbl = QLabel("🏠 Dashboard  ›  Settings")
        self.crumb_lbl.setObjectName("Breadcrumb")
        root.addWidget(self.crumb_lbl)

        self.title_lbl = QLabel("Settings & System Controls (₹0 Budget Stack)")
        self.title_lbl.setObjectName("PageTitle")
        self.sub_lbl = QLabel("Configure Village Profile, SMS Adapter (Mock / Android Wi-Fi Gateway), AI Engine & SQLite Sync")
        self.sub_lbl.setObjectName("PageSubtitle")
        root.addWidget(self.title_lbl)
        root.addWidget(self.sub_lbl)
        if self.translator:
            tr = self.translator
            def _retranslate(_lang: str = "") -> None:
                self.crumb_lbl.setText(tr.tr("settings_crumb"))
                self.title_lbl.setText(tr.tr("settings_title"))
                self.sub_lbl.setText(tr.tr("settings_subtitle"))
            tr.language_changed.connect(_retranslate)
            _retranslate()

        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        # Village Profile Card
        v_card = QFrame()
        v_card.setObjectName("Card")
        v_lay = QVBoxLayout(v_card)
        v_lay.setContentsMargins(16, 14, 16, 14)
        v_lay.addWidget(QLabel("<b>Village Profile</b>"))
        v_form = QFormLayout()
        vp = self.scaffold_repo.get_village_profile()
        self.v_en = QLineEdit(vp["village_name_en"])
        self.v_mr = QLineEdit(vp["village_name_mr"])
        self.tal_en = QLineEdit(vp["taluka_en"])
        self.dist_en = QLineEdit(vp["district_en"])
        v_form.addRow("Village (EN):", self.v_en)
        v_form.addRow("Village (MR):", self.v_mr)
        v_form.addRow("Taluka:", self.tal_en)
        v_form.addRow("District:", self.dist_en)
        v_lay.addLayout(v_form)
        v_save = QPushButton("Save Village Profile")
        v_save.setObjectName("PrimaryBtn")
        v_save.clicked.connect(self._save_village)
        v_lay.addWidget(v_save)
        top_row.addWidget(v_card, 1)

        # AI, SMS & Sync Card
        sys_card = QFrame()
        sys_card.setObjectName("Card")
        sys_lay = QVBoxLayout(sys_card)
        sys_lay.setContentsMargins(16, 14, 16, 14)
        sys_lay.addWidget(QLabel("<b>Integrations & Sync (₹0 Free Tier)</b>"))
        sys_form = QFormLayout()
        self.sms_combo = QComboBox()
        self.sms_combo.addItem("Mock SMS Logger (₹0 Dev)", "mock")
        self.sms_combo.addItem("Android Wi-Fi SMS Gateway (₹0 Live Demo)", "android_gateway")
        self.sms_combo.addItem("MSG91 (Production DLT)", "msg91")
        self.sms_combo.addItem("Fast2SMS (Production)", "fast2sms")
        idx = self.sms_combo.findData(self.sms_service.active_adapter_name)
        if idx >= 0:
            self.sms_combo.setCurrentIndex(idx)
        self.sms_combo.currentIndexChanged.connect(self._change_sms)

        self.sync_info = QLabel()
        self.gw_url = QLineEdit(self.settings.android_sms_gateway_url)
        self.gw_url.setPlaceholderText("http://192.168.1.50:8082/")
        self.gw_token = QLineEdit(self.settings.android_sms_gateway_token)
        self.gw_token.setPlaceholderText("Traccar Local Service Token")
        self.test_phone = QLineEdit(self.settings.sms_test_phone or "+91")
        self.test_phone.setPlaceholderText("10-digit or +91 phone for Test SMS")
        self.portal_url = QLineEdit(self.settings.portal_base_url)
        self.portal_url.setPlaceholderText("http://localhost:5173")
        self.upi_id = QLineEdit(self.settings.office_upi_id)
        self.upi_id.setPlaceholderText("grampanchayat@sbi")
        self.admin_pin = QLineEdit(self.settings.admin_pin)
        self.admin_pin.setEchoMode(QLineEdit.EchoMode.Password)
        self.admin_pin.setPlaceholderText("Leave empty to disable Login PIN")
        self.lan_check = QCheckBox("Allow Phone Wi-Fi Bridge (0.0.0.0:8787 on next launch)")
        self.lan_check.setChecked(bool(self.settings.allow_lan_bridge))

        sys_form.addRow("AI Provider:", QLabel(self.ai_service.provider_name))
        sys_form.addRow("Supabase Cloud:", QLabel("Configured" if self.settings.has_supabase else "Local Live Bridge (http://127.0.0.1:8787)"))
        sys_form.addRow("SMS Adapter:", self.sms_combo)
        sys_form.addRow("Gateway URL:", self.gw_url)
        sys_form.addRow("Gateway Token:", self.gw_token)
        sys_form.addRow("Test Phone:", self.test_phone)
        sys_form.addRow("Portal URL:", self.portal_url)
        sys_form.addRow("Office UPI ID:", self.upi_id)
        sys_form.addRow("Office PIN:", self.admin_pin)
        sys_form.addRow("Phone Wi-Fi:", self.lan_check)
        sys_form.addRow("Sync Queue:", self.sync_info)
        sys_lay.addLayout(sys_form)

        btn_row = QHBoxLayout()
        save_sms = QPushButton("💾 Save Config")
        save_sms.setObjectName("PrimaryBtn")
        save_sms.clicked.connect(self._save_sms_config)
        sync_btn = QPushButton("🔄 Force Sync")
        sync_btn.setObjectName("SecondaryBtn")
        sync_btn.clicked.connect(self.sync_cb)
        test_sms = QPushButton("📲 Test SMS")
        test_sms.setObjectName("SecondaryBtn")
        test_sms.clicked.connect(self._test_sms)
        qr_btn = QPushButton("📱 Phone Demo QR")
        qr_btn.setObjectName("SecondaryBtn")
        qr_btn.clicked.connect(self._show_phone_demo_qr)
        btn_row.addWidget(save_sms)
        btn_row.addWidget(sync_btn)
        btn_row.addWidget(test_sms)
        btn_row.addWidget(qr_btn)
        sys_lay.addLayout(btn_row)
        top_row.addWidget(sys_card, 1)

        root.addLayout(top_row)

        # Feature #6: Live Village Utility Status Controls (synced to Villager Home!)
        util_card = QFrame()
        util_card.setObjectName("Card")
        u_lay = QVBoxLayout(util_card)
        u_lay.setContentsMargins(16, 12, 16, 12)
        u_lay.addWidget(QLabel("<b>Live Village Utility Status (Visible on Villager Home)</b>"))
        u_row = QHBoxLayout()
        self._util_combos: dict[str, tuple[QComboBox, QLineEdit]] = {}
        for u in self.scaffold_repo.list_utilities():
            box = QFrame()
            box.setObjectName("UtilBox")
            box.setStyleSheet("QFrame#UtilBox { background:#F8FAFC; border:1px solid #E2E8F0; border-radius:8px; }")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(10, 8, 10, 8)
            bl.addWidget(QLabel(f"<b>{u['label_en']} ({u['label_mr']})</b>"))
            cb = QComboBox()
            cb.addItems(["Normal", "Maintenance", "Fault"])
            cb.setCurrentText(u["status"])
            det = QLineEdit(u["detail_mr"])
            det.setPlaceholderText("Status message...")
            btn = QPushButton("Update")
            btn.setObjectName("SecondaryBtn")
            btn.clicked.connect(lambda _=False, uid=u["id"], c=cb, d=det: self._save_utility(uid, c.currentText(), d.text()))
            bl.addWidget(cb)
            bl.addWidget(det)
            bl.addWidget(btn)
            self._util_combos[u["id"]] = (cb, det)
            u_row.addWidget(box, 1)
        u_lay.addLayout(u_row)
        root.addWidget(util_card)

        # SMS Audit Log Table
        root.addWidget(QLabel("<b>Recent SMS Audit Log</b>"))
        self.sms_table = QTableWidget(0, 6)
        self.sms_table.setMinimumHeight(260)
        self.sms_table.setHorizontalHeaderLabels(["Time", "Phone / Audience", "Event", "Adapter", "Status", "Message"])
        self.sms_table.verticalHeader().setVisible(False)
        self.sms_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.sms_table)
        self.refresh()

    def refresh(self) -> None:
        self.sync_info.setText(f"{self.db.pending_sync_count()} pending / {self.db.failed_sync_count()} failed")
        logs = self.scaffold_repo.list_sms_logs()
        self.sms_table.setRowCount(len(logs))
        for i, row in enumerate(logs):
            self.sms_table.setRowHeight(i, 42)
            self.sms_table.setItem(i, 0, QTableWidgetItem(row["created_at"][:19].replace("T", " ")))
            self.sms_table.setItem(i, 1, QTableWidgetItem(row["phone_number"]))
            self.sms_table.setItem(i, 2, QTableWidgetItem(row["event_type"]))
            self.sms_table.setItem(i, 3, QTableWidgetItem(row["adapter_used"]))
            self.sms_table.setItem(i, 4, QTableWidgetItem(row.get("delivery_status", "")))
            self.sms_table.setItem(i, 5, QTableWidgetItem(row["message_body"]))

    def _save_village(self) -> None:
        self.scaffold_repo.update_village_profile(
            self.v_en.text().strip(),
            self.v_mr.text().strip(),
            self.tal_en.text().strip(),
            self.dist_en.text().strip(),
        )
        self.notify_cb("Village profile updated.", "success")

    def _apply_sms_settings(self) -> None:
        self.settings.android_sms_gateway_url = self.gw_url.text().strip()
        self.settings.android_sms_gateway_token = self.gw_token.text().strip()
        self.settings.sms_test_phone = self.test_phone.text().strip()
        self.settings.portal_base_url = self.portal_url.text().strip() or "http://localhost:5173"
        self.settings.office_upi_id = self.upi_id.text().strip() or "grampanchayat.awasari@sbi"
        self.settings.admin_pin = self.admin_pin.text().strip()
        self.settings.allow_lan_bridge = self.lan_check.isChecked()
        mode = self.sms_combo.currentData()
        self.sms_service.set_adapter(mode)
        self.scaffold_repo.save_sms_settings(self.settings)

    def _save_sms_config(self) -> None:
        self._apply_sms_settings()
        self.notify_cb(
            f"Configuration saved ('{self.sms_service.active_adapter_name}'). Restart app if LAN Wi-Fi setting changed.",
            "success",
        )

    def _show_phone_demo_qr(self) -> None:
        self._apply_sms_settings()
        lan_ip = "127.0.0.1"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            lan_ip = s.getsockname()[0]
            s.close()
        except Exception:
            pass
        lan_portal = f"http://{lan_ip}:5173/"
        dlg = QDialog(self)
        dlg.setWindowTitle("Phone Wi-Fi Live Demo QR")
        dlg.setMinimumWidth(360)
        lay = QVBoxLayout(dlg)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl = QLabel(f"<b>Open Villager Portal on Phone (Same Wi-Fi)</b><br/>{lan_portal}<br/>Bridge: http://{lan_ip}:8787")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)
        try:
            import qrcode
            qr = qrcode.make(lan_portal)
            buf = BytesIO()
            qr.save(buf, format="PNG")
            pix = QPixmap()
            pix.loadFromData(buf.getvalue(), "PNG")
            qr_lbl = QLabel()
            qr_lbl.setPixmap(pix.scaled(220, 220, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(qr_lbl)
        except Exception:
            lay.addWidget(QLabel("(Install qrcode package to preview QR image)"))
        note = QLabel("Tip: Enable 'Allow Phone Wi-Fi Bridge' above & run Vite with --host.")
        note.setWordWrap(True)
        note.setStyleSheet("font-size: 11px; color: #64748B;")
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(note)
        dlg.exec()

    def _change_sms(self) -> None:
        self._apply_sms_settings()
        self.notify_cb(f"SMS Adapter switched & saved ('{self.sms_service.active_adapter_name}').", "info")

    def _test_sms(self) -> None:
        self._apply_sms_settings()
        target = self.test_phone.text().strip()
        res = self.sms_service.send_test_sms(target)
        self.refresh()
        self.notify_cb(f"Test SMS via '{res.adapter_name}': {res.status} ({res.detail})", "success" if res.success else "warning")

    def _save_utility(self, uid: str, status: str, detail_mr: str) -> None:
        self.scaffold_repo.update_utility_status(uid, status, detail_mr, detail_mr)
        self.notify_cb(f"Utility '{uid}' updated to {status} (live on Villager Web!).", "success")
