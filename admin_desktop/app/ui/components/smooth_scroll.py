"""Butter-smooth animated QScrollArea for lag-free 60fps mouse-wheel scrolling."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QScrollArea


class SmoothScrollArea(QScrollArea):
    """Interpolates vertical wheel deltas smoothly with OutCubic easing."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self._target_y = 0
        self._anim = QPropertyAnimation(self.verticalScrollBar(), b"value", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def wheelEvent(self, event: QWheelEvent) -> None:
        bar = self.verticalScrollBar()
        if bar.maximum() <= 0:
            super().wheelEvent(event)
            return

        delta = event.angleDelta().y()
        if delta == 0:
            super().wheelEvent(event)
            return

        # Accumulate smooth scroll target for responsive trackpad & mouse wheel
        if self._anim.state() != QPropertyAnimation.State.Running:
            self._target_y = bar.value()
        step = int(-delta * 0.85)
        self._target_y = max(bar.minimum(), min(bar.maximum(), self._target_y + step))

        self._anim.stop()
        self._anim.setStartValue(bar.value())
        self._anim.setEndValue(self._target_y)
        self._anim.start()
        event.accept()
