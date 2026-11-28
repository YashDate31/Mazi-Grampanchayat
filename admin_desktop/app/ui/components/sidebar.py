"""Fixed 240px Left Sidebar with Mazi Grampanchayat Brand + 12 Navigation Modules."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from app.i18n.translator import Translator


NAV_ITEMS = [
    ("dashboard", "🏠", "nav_dashboard"),
    ("complaints", "📝", "nav_complaints"),
    ("certificates", "📄", "nav_certificates"),
    ("schemes", "🌱", "nav_schemes"),
    ("finance", "💰", "nav_finance"),
    ("works", "🏗️", "nav_works"),
    ("waste", "♻️", "nav_waste"),
    ("sabha", "👥", "nav_sabha"),
    ("notices", "🔔", "nav_notices"),
    ("reports", "📊", "nav_reports"),
    ("users", "🛡️", "nav_users"),
    ("settings", "⚙️", "nav_settings"),
]


class SidebarWidget(QWidget):
    nav_selected = Signal(str)

    def __init__(self, translator: Translator) -> None:
        super().__init__()
        self.translator = translator
        self.setObjectName("Sidebar")
        self.setFixedWidth(240)
        self._buttons: dict[str, QPushButton] = {}
        self._active_key = "dashboard"

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 16, 14, 14)
        root.setSpacing(12)

        # Brand Header
        brand_row = QHBoxLayout()
        logo = QLabel("🏛️")
        logo.setFixedSize(38, 38)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(
            "background-color: #DCFCE7; color: #1B7F4C; border-radius: 10px; font-size: 20px;"
        )
        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        self.brand_title = QLabel(self.translator.tr("app_title"))
        self.brand_title.setObjectName("BrandTitle")
        self.brand_sub = QLabel(self.translator.tr("admin_panel"))
        self.brand_sub.setObjectName("BrandSub")
        brand_col.addWidget(self.brand_title)
        brand_col.addWidget(self.brand_sub)
        brand_row.addWidget(logo)
        brand_row.addLayout(brand_col, 1)
        root.addLayout(brand_row)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #E2E8F0;")
        root.addWidget(sep)

        # Scrollable 12-item Navigation
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll_inner = QWidget()
        nav_layout = QVBoxLayout(scroll_inner)
        nav_layout.setContentsMargins(0, 4, 0, 4)
        nav_layout.setSpacing(4)

        for key, icon, tr_key in NAV_ITEMS:
            btn = QPushButton(f"  {icon}   {self.translator.tr(tr_key)}")
            btn.setObjectName("NavItem")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self.select_tab(k))
            self._buttons[key] = btn
            nav_layout.addWidget(btn)

        nav_layout.addStretch(1)
        scroll.setWidget(scroll_inner)
        root.addWidget(scroll, 1)

        footer = QLabel("₹0 Offline-First Edition")
        footer.setStyleSheet(
            "background-color: #F8FAFC; color: #64748B; border: 1px solid #E2E8F0; "
            "border-radius: 8px; padding: 6px 10px; font-size: 11px;"
        )
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(footer)

        self.select_tab("dashboard")
        self.translator.language_changed.connect(self.retranslate)

    def select_tab(self, key: str) -> None:
        self._active_key = key
        for k, btn in self._buttons.items():
            btn.setProperty("active", "true" if k == key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.nav_selected.emit(key)

    def retranslate(self) -> None:
        self.brand_title.setText(self.translator.tr("app_title"))
        self.brand_sub.setText(self.translator.tr("admin_panel"))
        for key, icon, tr_key in NAV_ITEMS:
            self._buttons[key].setText(f"  {icon}   {self.translator.tr(tr_key)}")
