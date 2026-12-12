"""Fixed 240px Left Sidebar with Crest Logo, SVG Icons & Escaped Ampersands."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app.i18n.translator import Translator
from app.ui.components.icons import get_crest_pixmap, get_nav_icon
from app.ui.components.smooth_scroll import SmoothScrollArea


NAV_ITEMS = [
    ("dashboard", "nav_dashboard"),
    ("complaints", "nav_complaints"),
    ("certificates", "nav_certificates"),
    ("doc_signing", "nav_doc_signing"),
    ("emergency", "nav_emergency"),
    ("schemes", "nav_schemes"),
    ("finance", "nav_finance"),
    ("works", "nav_works"),
    ("waste", "nav_waste"),
    ("sabha", "nav_sabha"),
    ("notices", "nav_notices"),
    ("reports", "nav_reports"),
    ("users", "nav_users"),
    ("settings", "nav_settings"),
]


class SidebarWidget(QFrame):
    nav_selected = Signal(str)

    def __init__(self, translator: Translator) -> None:
        super().__init__()
        self.translator = translator
        self.setObjectName("Sidebar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(250)
        self._buttons: dict[str, QPushButton] = {}
        self._active_key = "dashboard"

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 16, 14, 14)
        root.setSpacing(12)

        # Brand Header with custom Mazi Grampanchayat crest logo
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo = QLabel()
        logo.setFixedSize(44, 44)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setPixmap(get_crest_pixmap(44))

        brand_col = QVBoxLayout()
        brand_col.setSpacing(1)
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
        sep.setStyleSheet("background-color: #14533E; max-height: 1px; border: none;")
        root.addWidget(sep)

        scroll = SmoothScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_inner = QWidget()
        scroll_inner.setObjectName("SidebarNavCanvas")
        scroll_inner.setStyleSheet("QWidget#SidebarNavCanvas { background: transparent; border: none; }")
        nav_layout = QVBoxLayout(scroll_inner)
        nav_layout.setContentsMargins(0, 4, 0, 4)
        nav_layout.setSpacing(4)

        for key, tr_key in NAV_ITEMS:
            label = self.translator.tr(tr_key).replace("&", "&&")
            btn = QPushButton(f"  {label}")
            btn.setObjectName("NavItem")
            btn.setIcon(get_nav_icon(key, active=(key == "dashboard"), size=18))
            btn.setIconSize(QSize(18, 18))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self.select_tab(k))
            self._buttons[key] = btn
            nav_layout.addWidget(btn)

        nav_layout.addStretch(1)
        scroll.setWidget(scroll_inner)
        root.addWidget(scroll, 1)

        self.select_tab("dashboard")
        self.translator.language_changed.connect(self.retranslate)

    def select_tab(self, key: str) -> None:
        self._active_key = key
        for k, btn in self._buttons.items():
            is_active = k == key
            btn.setProperty("active", "true" if is_active else "false")
            btn.setIcon(get_nav_icon(k, active=is_active, size=18))
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.nav_selected.emit(key)

    def retranslate(self) -> None:
        self.brand_title.setText(self.translator.tr("app_title"))
        self.brand_sub.setText(self.translator.tr("admin_panel"))
        for key, tr_key in NAV_ITEMS:
            label = self.translator.tr(tr_key).replace("&", "&&")
            self._buttons[key].setText(f"  {label}")
