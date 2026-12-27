"""Clickable Photo Lightbox & helper supporting both local files and base64 data URLs."""

from __future__ import annotations

import base64
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout


_PIXMAP_CACHE: dict[str, QPixmap] = {}


def pixmap_from_src(src: str) -> QPixmap | None:
    """Load and cache a QPixmap from either a local path or a base64 data:image URL."""
    if not src:
        return None
    cached = _PIXMAP_CACHE.get(src)
    if cached is not None and not cached.isNull():
        return cached
    pix: QPixmap | None = None
    if src.startswith("data:image/") and "," in src:
        try:
            raw = base64.b64decode(src.split(",", 1)[1])
            candidate = QPixmap()
            if candidate.loadFromData(raw):
                pix = candidate
        except Exception:
            return None
    elif Path(src).exists():
        candidate = QPixmap(src)
        if not candidate.isNull():
            pix = candidate
    if pix is not None:
        if len(_PIXMAP_CACHE) >= 128:
            _PIXMAP_CACHE.pop(next(iter(_PIXMAP_CACHE)))
        _PIXMAP_CACHE[src] = pix
    return pix


class PhotoLightbox(QDialog):
    def __init__(self, image_src: str, title: str = "Field Photo", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(560, 420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        lbl = QLabel()
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pix = pixmap_from_src(image_src)
        if pix:
            lbl.setPixmap(
                pix.scaled(520, 340, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )
        else:
            lbl.setText("No photo file found locally.")
        layout.addWidget(lbl, 1)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("SecondaryBtn")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)
