"""Butter-smooth 60fps wheel scrolling for QScrollArea & child QTableWidget / QAbstractItemView."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPropertyAnimation, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QAbstractItemView, QAbstractScrollArea, QFrame, QScrollArea, QTableWidget, QVBoxLayout, QWidget


def reset_table(table: QTableWidget) -> None:
    """Safely detach and delete cell widgets before repopulating so zero ghost widgets remain."""
    for r in range(table.rowCount()):
        for c in range(table.columnCount()):
            w = table.cellWidget(r, c)
            if w is not None:
                table.removeCellWidget(r, c)
                w.hide()
                w.setParent(None)
                w.deleteLater()
    table.clearContents()
    table.setRowCount(0)


class _SmoothWheelFilter(QObject):
    """Smooths wheel scrolling on any QAbstractScrollArea and bubbles unused wheel deltas up."""

    def __init__(self, area: QAbstractScrollArea) -> None:
        super().__init__(area)
        self.area = area
        bar = area.verticalScrollBar()
        self._target_y = bar.value()
        self._anim = QPropertyAnimation(bar, b"value", self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if event.type() != QEvent.Type.Wheel or not isinstance(event, QWheelEvent):
            return False

        # Ignore zoom gestures
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            return False

        bar = self.area.verticalScrollBar()
        if not bar or bar.maximum() <= 0:
            # Let parent SmoothScrollArea handle scrolling if this inner widget cannot scroll
            parent = self.area.parentWidget()
            while parent is not None:
                if isinstance(parent, SmoothScrollArea):
                    parent.handle_child_wheel(event)
                    return True
                parent = parent.parentWidget()
            return False

        pixel_dy = event.pixelDelta().y()
        angle_dy = event.angleDelta().y()
        if pixel_dy != 0:
            step = -pixel_dy
        elif angle_dy != 0:
            step = int(-angle_dy * 0.9)
        else:
            return False

        # If already at boundary and scrolling past it, bubble to parent SmoothScrollArea
        if (step < 0 and bar.value() <= bar.minimum()) or (step > 0 and bar.value() >= bar.maximum()):
            parent = self.area.parentWidget()
            while parent is not None:
                if isinstance(parent, SmoothScrollArea):
                    parent.handle_child_wheel(event)
                    return True
                parent = parent.parentWidget()
            return False

        if self._anim.state() != QPropertyAnimation.State.Running:
            self._target_y = bar.value()
        self._target_y = max(bar.minimum(), min(bar.maximum(), self._target_y + step))

        self._anim.stop()
        self._anim.setStartValue(bar.value())
        self._anim.setEndValue(self._target_y)
        self._anim.start()
        event.accept()
        return True


def install_smooth_scrolling(root_widget: QWidget) -> None:
    """Attach smooth pixel wheel scrolling to all tables/scroll areas inside root_widget."""
    for view in root_widget.findChildren(QAbstractItemView):
        view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        view.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        if not view.property("_smooth_filter_installed"):
            flt = _SmoothWheelFilter(view)
            view.viewport().installEventFilter(flt)
            view.installEventFilter(flt)
            view.setProperty("_smooth_filter_installed", True)


class SmoothScrollArea(QScrollArea):
    """Interpolates vertical wheel deltas smoothly with OutCubic easing."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setObjectName("ScrollViewport")
        self.viewport().setStyleSheet("QWidget#ScrollViewport { background: transparent; border: none; }")
        self._target_y = 0
        self._anim = QPropertyAnimation(self.verticalScrollBar(), b"value", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def handle_child_wheel(self, event: QWheelEvent) -> None:
        self.wheelEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        bar = self.verticalScrollBar()
        if bar.maximum() <= 0:
            super().wheelEvent(event)
            return

        pixel_dy = event.pixelDelta().y()
        angle_dy = event.angleDelta().y()
        if pixel_dy != 0:
            step = -pixel_dy
        elif angle_dy != 0:
            step = int(-angle_dy * 0.95)
        else:
            super().wheelEvent(event)
            return

        if self._anim.state() != QPropertyAnimation.State.Running:
            self._target_y = bar.value()
        self._target_y = max(bar.minimum(), min(bar.maximum(), self._target_y + step))

        self._anim.stop()
        self._anim.setStartValue(bar.value())
        self._anim.setEndValue(self._target_y)
        self._anim.start()
        event.accept()


def make_page_scroll(page: QWidget, margins: tuple[int, int, int, int] = (20, 16, 20, 22), spacing: int = 12) -> QVBoxLayout:
    """Wrap any view QWidget in a transparent SmoothScrollArea and return the inner QVBoxLayout."""
    outer = QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    scroll = SmoothScrollArea()
    outer.addWidget(scroll)

    container = QWidget()
    container.setObjectName("ScrollCanvas")
    container.setStyleSheet("QWidget#ScrollCanvas { background: transparent; border: none; }")
    lay = QVBoxLayout(container)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    scroll.setWidget(container)
    return lay
