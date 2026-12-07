"""Clickable Photo Lightbox & helper supporting both local files and base64 data URLs."""

from __future__ import annotations

import base64
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout


def pixmap_from_src(src: str) -> QPixmap | None:
    """Load a QPixmap from either a local path or a base64 data:image URL."""
    if not src:
        return None
    if src.startswith("data:image/") and "," in src:
        try:
            raw = base64.b64decode(src.split(",", 1)[1])
            pix = QPixmap()
            if pix.loadFromData(raw):
                return pix
        except Exception:
            return None
    if Path(src).exists():
        pix = QPixmap(src)
        return pix if not pix.isNull() else None
    return None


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
