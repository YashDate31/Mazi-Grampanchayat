"""Non-blocking toast banner widget."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel


class ToastBanner(QLabel):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setVisible(False)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, text: str, kind: str = "success", duration_ms: int = 3500) -> None:
        palette = {
            "success": ("#FFFFFF", "#15803D"),
            "info": ("#FFFFFF", "#1D4ED8"),
            "warning": ("#78350F", "#FEF3C7"),
            "error": ("#FFFFFF", "#B91C1C"),
        }
        fg, bg = palette.get(kind, ("#FFFFFF", "#15803D"))
        self.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border-radius: 8px; "
            "padding: 8px 16px; font-size: 12.5px; font-weight: 600;"
        )
        self.setText(text)
        self.adjustSize()
        if self.parent():
            pw = self.parent().width()
            self.move(max(20, (pw - self.width()) // 2), 72)
        self.show()
        self.raise_()
        self._timer.start(duration_ms)
