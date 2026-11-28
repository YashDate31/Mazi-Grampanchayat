"""Semantic Status Pill Badge & centered table cell wrapper."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget


BADGE_STYLES = {
    "Pending": ("#B45309", "#FEF3C7"),
    "Scheduled": ("#B45309", "#FEF3C7"),
    "Under Review": ("#1D4ED8", "#DBEAFE"),
    "In Progress": ("#1D4ED8", "#DBEAFE"),
    "Tendering": ("#6D28D9", "#EDE9FE"),
    "Resolved": ("#15803D", "#DCFCE7"),
    "Completed": ("#15803D", "#DCFCE7"),
    "Approved": ("#15803D", "#DCFCE7"),
    "Active": ("#15803D", "#DCFCE7"),
    "Sent": ("#15803D", "#DCFCE7"),
    "Delayed": ("#B91C1C", "#FEE2E2"),
    "Rejected": ("#B91C1C", "#FEE2E2"),
    "Overdue": ("#B91C1C", "#FEE2E2"),
    "Inactive": ("#475569", "#F1F5F9"),
    "Urgent": ("#B91C1C", "#FEE2E2"),
    "High": ("#C2410C", "#FFEDD5"),
    "Medium": ("#1D4ED8", "#DBEAFE"),
    "Low": ("#475569", "#F1F5F9"),
    "Income": ("#15803D", "#DCFCE7"),
    "Expense": ("#B91C1C", "#FEE2E2"),
}


class StatusBadge(QLabel):
    def __init__(self, text: str, variant: str | None = None) -> None:
        super().__init__(text)
        key = variant or text
        fg, bg = BADGE_STYLES.get(key, ("#334155", "#E2E8F0"))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(24)
        self.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border-radius: 11px; "
            "padding: 2px 10px; font-size: 11px; font-weight: 700;"
        )


def badge_cell(text: str, variant: str | None = None) -> QWidget:
    """Wrap StatusBadge inside a centered cell container so it never stretches to row height."""
    container = QWidget()
    lay = QHBoxLayout(container)
    lay.setContentsMargins(4, 4, 4, 4)
    lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay.addWidget(StatusBadge(text, variant))
    return container
