"""Clean Top Header Bar matching ui design.pdf (no cluttered Offline pill)."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from app.db.models import UserSession
from app.i18n.translator import Translator
from app.ui.components.icons import get_icon


class TopBarWidget(QWidget):
    sidebar_toggled = Signal()
    back_clicked = Signal()
    forward_clicked = Signal()
    search_submitted = Signal(str)
    sync_clicked = Signal()
    copilot_toggled = Signal()
    notifications_clicked = Signal()

    def __init__(self, translator: Translator, session: UserSession) -> None:
        super().__init__()
        self.translator = translator
        self.setObjectName("TopBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(64)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 20, 10)
        layout.setSpacing(10)

        self.menu_btn = QPushButton("☰")
        self.menu_btn.setObjectName("SecondaryBtn")
        self.menu_btn.setFixedSize(36, 36)
        self.menu_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.menu_btn.clicked.connect(self.sidebar_toggled.emit)
        layout.addWidget(self.menu_btn)

        self.back_btn = QPushButton("←")
        self.back_btn.setObjectName("SecondaryBtn")
        self.back_btn.setFixedSize(34, 34)
        self.back_btn.setToolTip("Back (Alt+Left)")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.setEnabled(False)
        self.back_btn.clicked.connect(self.back_clicked.emit)
        layout.addWidget(self.back_btn)

        self.fwd_btn = QPushButton("→")
        self.fwd_btn.setObjectName("SecondaryBtn")
        self.fwd_btn.setFixedSize(34, 34)
        self.fwd_btn.setToolTip("Forward (Alt+Right)")
        self.fwd_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fwd_btn.setEnabled(False)
        self.fwd_btn.clicked.connect(self.forward_clicked.emit)
        layout.addWidget(self.fwd_btn)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("GlobalSearch")
        self.search_input.setPlaceholderText(self.translator.tr("search_placeholder"))
        self.search_input.setMinimumWidth(360)
        self.search_input.setMaximumWidth(640)
        self.search_input.returnPressed.connect(lambda: self.search_submitted.emit(self.search_input.text()))
        layout.addWidget(self.search_input, 1)

        layout.addStretch(1)

        # Notification Bell
        self.bell_btn = QPushButton(" 2")
        self.bell_btn.setIcon(get_icon("bell", "#475569", 16))
        self.bell_btn.setIconSize(QSize(16, 16))
        self.bell_btn.setObjectName("SecondaryBtn")
        self.bell_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bell_btn.clicked.connect(self.notifications_clicked.emit)
        layout.addWidget(self.bell_btn)

        # Language Selector
        self.lang_combo = QComboBox()
        self.lang_combo.addItem("🌐 English", "en")
        self.lang_combo.addItem("🌐 मराठी", "mr")
        self.lang_combo.setCurrentIndex(0 if translator.lang == "en" else 1)
        self.lang_combo.currentIndexChanged.connect(self._on_lang_changed)
        layout.addWidget(self.lang_combo)

        # AI Copilot Toggle
        self.copilot_btn = QPushButton(f" {self.translator.tr('ai_copilot')}")
        self.copilot_btn.setIcon(get_icon("sparkles", "#1D4ED8", 16))
        self.copilot_btn.setIconSize(QSize(16, 16))
        self.copilot_btn.setObjectName("AiBtn")
        self.copilot_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copilot_btn.clicked.connect(self.copilot_toggled.emit)
        layout.addWidget(self.copilot_btn)

        # Official Profile Pill with subtle sync status dot on avatar
        prof_box = QHBoxLayout()
        prof_box.setSpacing(8)
        self.avatar = QLabel(session.full_name[:1].upper())
        self.avatar.setFixedSize(36, 36)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avatar.setStyleSheet(
            "background-color: #1B7F4C; color: white; border-radius: 18px; font-weight: 700; font-size: 13px;"
        )
        name_col = QVBoxLayout()
        name_col.setSpacing(0)
        name_lbl = QLabel(session.full_name)
        name_lbl.setStyleSheet("font-size: 12.5px; font-weight: 700;")
        self.role_lbl = QLabel(session.role_display)
        self.role_lbl.setStyleSheet("font-size: 11px; color: #64748B;")
        name_col.addWidget(name_lbl)
        name_col.addWidget(self.role_lbl)
        prof_box.addWidget(self.avatar)
        prof_box.addLayout(name_col)
        layout.addLayout(prof_box)

        self.translator.language_changed.connect(self.retranslate)

    def _on_lang_changed(self) -> None:
        self.translator.set_language(self.lang_combo.currentData())

    def update_sync_badge(self, is_online: bool, message: str, pending: int) -> None:
        """Keep sync status non-intrusive as a tooltip on the official profile."""
        suffix = f" ({pending} queued)" if pending > 0 else ""
        self.avatar.setToolTip(f"Sync Status: {message}{suffix}")
        self.role_lbl.setToolTip(f"Sync Status: {message}{suffix}")

    def update_bell_count(self, overdue_count: int) -> None:
        self.bell_btn.setText(f" {overdue_count}")

    def retranslate(self) -> None:
        self.search_input.setPlaceholderText(self.translator.tr("search_placeholder"))
        self.copilot_btn.setText(f" {self.translator.tr('ai_copilot')}")
