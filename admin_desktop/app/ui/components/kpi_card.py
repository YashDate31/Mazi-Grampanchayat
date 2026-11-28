"""Reusable KPI Metric Card matching ui design.pdf."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout


class KpiCard(QFrame):
    def __init__(self, title: str, value: str, subtitle: str = "", accent_color: str = "#1B7F4C", icon_text: str = "●") -> None:
        super().__init__()
        self.setObjectName("KpiCard")
        self.setMinimumHeight(96)

        root = QHBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(12)

        icon_lbl = QLabel(icon_text)
        icon_lbl.setFixedSize(40, 40)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setStyleSheet(
            f"background-color: {accent_color}1A; color: {accent_color}; "
            "border-radius: 10px; font-size: 18px; font-weight: 700;"
        )
        root.addWidget(icon_lbl)

        col = QVBoxLayout()
        col.setSpacing(3)
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-size: 12px; color: #64748B; font-weight: 600;")
        self.value_lbl = QLabel(value)
        self.value_lbl.setStyleSheet("font-size: 22px; color: #0F172A; font-weight: 700;")
        self.sub_lbl = QLabel(subtitle)
        self.sub_lbl.setStyleSheet("font-size: 11px; color: #475569;")

        col.addWidget(self.title_lbl)
        col.addWidget(self.value_lbl)
        if subtitle:
            col.addWidget(self.sub_lbl)
        root.addLayout(col, 1)

    def update_data(self, title: str, value: str, subtitle: str = "") -> None:
        self.title_lbl.setText(title)
        self.value_lbl.setText(value)
        self.sub_lbl.setText(subtitle)
