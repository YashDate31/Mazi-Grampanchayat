"""Top Header Bar: Global Search, Sync Badge, Language Toggle, Bell, AI Copilot, User Profile."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from app.db.models import UserSession
from app.i18n.translator import Translator


class TopBarWidget(QWidget):
    sidebar_toggled = Signal()
    search_submitted = Signal(str)
    sync_clicked = Signal()
    copilot_toggled = Signal()
    notifications_clicked = Signal()

    def __init__(self, translator: Translator, session: UserSession) -> None:
        super().__init__()
        self.translator = translator
        self.setObjectName("TopBar")
        self.setFixedHeight(64)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 20, 10)
        layout.setSpacing(12)

        self.menu_btn = QPushButton("☰")
        self.menu_btn.setObjectName("SecondaryBtn")
        self.menu_btn.setFixedSize(36, 36)
        self.menu_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.menu_btn.clicked.connect(self.sidebar_toggled.emit)
        layout.addWidget(self.menu_btn)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("GlobalSearch")
        self.search_input.setPlaceholderText(self.translator.tr("search_placeholder"))
        self.search_input.setMinimumWidth(300)
        self.search_input.returnPressed.connect(lambda: self.search_submitted.emit(self.search_input.text()))
        layout.addWidget(self.search_input, 1)

        self.sync_btn = QPushButton("● Offline Demo Mode")
        self.sync_btn.setObjectName("SyncBadge")
        self.sync_btn.setProperty("online", "false")
        self.sync_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sync_btn.clicked.connect(self.sync_clicked.emit)
        layout.addWidget(self.sync_btn)

        self.lang_combo = QComboBox()
        self.lang_combo.addItem("🌐 English", "en")
        self.lang_combo.addItem("🌐 मराठी", "mr")
        idx = 0 if translator.lang == "en" else 1
        self.lang_combo.setCurrentIndex(idx)
        self.lang_combo.currentIndexChanged.connect(self._on_lang_changed)
        layout.addWidget(self.lang_combo)

        self.bell_btn = QPushButton("🔔 2")
        self.bell_btn.setObjectName("SecondaryBtn")
        self.bell_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bell_btn.clicked.connect(self.notifications_clicked.emit)
        layout.addWidget(self.bell_btn)

        self.copilot_btn = QPushButton(f"✨ {self.translator.tr('ai_copilot')}")
        self.copilot_btn.setObjectName("AiBtn")
        self.copilot_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copilot_btn.clicked.connect(self.copilot_toggled.emit)
        layout.addWidget(self.copilot_btn)

        # Official Profile Pill
        prof_box = QHBoxLayout()
        prof_box.setSpacing(8)
        avatar = QLabel(session.full_name[:1].upper())
        avatar.setFixedSize(34, 34)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setStyleSheet(
            "background-color: #1B7F4C; color: white; border-radius: 17px; font-weight: 700;"
        )
        name_col = QVBoxLayout()
        name_col.setSpacing(0)
        name_lbl = QLabel(session.full_name)
        name_lbl.setStyleSheet("font-size: 12.5px; font-weight: 700;")
        role_lbl = QLabel(session.role_display)
        role_lbl.setStyleSheet("font-size: 11px; color: #64748B;")
        name_col.addWidget(name_lbl)
        name_col.addWidget(role_lbl)
        prof_box.addWidget(avatar)
        prof_box.addLayout(name_col)
        layout.addLayout(prof_box)

        self.translator.language_changed.connect(self.retranslate)

    def _on_lang_changed(self) -> None:
        code = self.lang_combo.currentData()
        self.translator.set_language(code)

    def update_sync_badge(self, is_online: bool, message: str, pending: int) -> None:
        self.sync_btn.setProperty("online", "true" if is_online else "false")
        suffix = f" ({pending} queued)" if pending > 0 else ""
        self.sync_btn.setText(f"● {message}{suffix}")
        self.sync_btn.style().unpolish(self.sync_btn)
        self.sync_btn.style().polish(self.sync_btn)

    def update_bell_count(self, overdue_count: int) -> None:
        self.bell_btn.setText(f"🔔 {overdue_count}")

    def retranslate(self) -> None:
        self.search_input.setPlaceholderText(self.translator.tr("search_placeholder"))
        self.copilot_btn.setText(f"✨ {self.translator.tr('ai_copilot')}")
