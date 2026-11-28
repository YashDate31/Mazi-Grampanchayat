"""Pastel-tinted KPI Metric Card matching ui design.pdf (uses Qt-safe rgba() tints & wrap)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout

from app.ui.components.icons import get_icon_pixmap


class KpiCard(QFrame):
    def __init__(
        self,
        title: str,
        value: str,
        subtitle: str = "",
        accent_color: str = "#1B7F4C",
        icon_name: str = "dashboard",
        bg_tint: str = "#FFFFFF",
    ) -> None:
        super().__init__()
        self.setObjectName("KpiCard")
        self.setMinimumHeight(104)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(160)
        self.setStyleSheet(
            f"QFrame#KpiCard {{ background-color: {bg_tint}; border: 1px solid #E2E8F0; border-radius: 12px; }}"
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 11, 12, 10)
        outer.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(10)

        c = QColor(accent_color)
        icon_bg = f"rgba({c.red()}, {c.green()}, {c.blue()}, 0.14)"

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(38, 38)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setPixmap(get_icon_pixmap(icon_name, color=accent_color, size=19))
        icon_lbl.setStyleSheet(f"background-color: {icon_bg}; border-radius: 10px;")
        top.addWidget(icon_lbl)

        col = QVBoxLayout()
        col.setSpacing(1)
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-size: 11.5px; color: #475569; font-weight: 600; background: transparent;")
        self.value_lbl = QLabel(value)
        self.value_lbl.setStyleSheet("font-size: 21px; color: #0F172A; font-weight: 700; background: transparent;")
        col.addWidget(self.title_lbl)
        col.addWidget(self.value_lbl)
        top.addLayout(col, 1)
        outer.addLayout(top)

        self.sub_lbl = QLabel(subtitle)
        self.sub_lbl.setTextFormat(Qt.TextFormat.RichText)
        self.sub_lbl.setWordWrap(True)
        self.sub_lbl.setStyleSheet("font-size: 10.5px; color: #475569; background: transparent;")
        outer.addWidget(self.sub_lbl)

    def update_data(self, title: str, value: str, subtitle_html: str = "") -> None:
        self.title_lbl.setText(title)
        self.value_lbl.setText(value)
        self.sub_lbl.setText(subtitle_html)
        self.sub_lbl.setVisible(bool(subtitle_html))
