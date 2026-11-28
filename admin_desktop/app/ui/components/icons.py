"""Crisp HiDPI SVG vector icons, Mazi Grampanchayat crest logo & scenic village banner."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


def _svg_pixmap(svg_str: str, width: int, height: int) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(svg_str.encode("utf-8")))
    pix = QPixmap(width, height)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    renderer.render(painter, QRectF(0, 0, width, height))
    painter.end()
    return pix


def _svg_icon(path_body: str, color: str = "#475569", size: int = 20) -> QIcon:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{path_body}</svg>'
    )
    return QIcon(_svg_pixmap(svg, size, size))


CREST_LOGO_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <defs>
    <linearGradient id="g1" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#16A34A"/>
      <stop offset="100%" stop-color="#15803D"/>
    </linearGradient>
  </defs>
  <circle cx="32" cy="32" r="30" fill="#ECFDF5" stroke="#BBF7D0" stroke-width="2"/>
  <path d="M8 46 Q22 38 34 45 T56 44 L56 54 Q32 62 8 54 Z" fill="#22C55E" opacity="0.25"/>
  <path d="M12 48 Q26 42 40 48 T54 47" stroke="#16A34A" stroke-width="2.5" fill="none"/>
  <!-- Panchayat Hall / Dome -->
  <path d="M22 28 L32 20 L42 28 Z" fill="url(#g1)"/>
  <rect x="24" y="28" width="16" height="14" rx="1" fill="#15803D"/>
  <rect x="27" y="31" width="2.5" height="9" fill="#FFFFFF"/>
  <rect x="31" y="31" width="2.5" height="9" fill="#FFFFFF"/>
  <rect x="35" y="31" width="2.5" height="9" fill="#FFFFFF"/>
  <!-- Flag -->
  <line x1="32" y1="14" x2="32" y2="20" stroke="#15803D" stroke-width="1.8"/>
  <path d="M32 14 L39 16 L32 18 Z" fill="#16A34A"/>
  <!-- Trees -->
  <circle cx="15" cy="34" r="5" fill="#16A34A"/>
  <rect x="14" y="38" width="2" height="6" fill="#15803D"/>
  <circle cx="49" cy="34" r="5" fill="#16A34A"/>
  <rect x="48" y="38" width="2" height="6" fill="#15803D"/>
</svg>
"""

VILLAGE_BANNER_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 96">
  <!-- Rolling hills -->
  <path d="M0 96 L0 56 Q70 28 150 56 T300 46 L360 36 L360 96 Z" fill="#86EFAC" opacity="0.55"/>
  <path d="M20 96 L20 68 Q110 48 210 70 T360 56 L360 96 Z" fill="#4ADE80" opacity="0.55"/>
  <path d="M0 96 L0 78 Q120 66 240 80 T360 72 L360 96 Z" fill="#22C55E" opacity="0.45"/>
  <!-- Trees -->
  <circle cx="95" cy="48" r="14" fill="#15803D"/>
  <circle cx="85" cy="54" r="10" fill="#16A34A"/>
  <rect x="92" y="58" width="5" height="18" fill="#78350F"/>
  <circle cx="290" cy="56" r="11" fill="#16A34A"/>
  <rect x="288" y="65" width="4" height="12" fill="#78350F"/>
  <!-- Village Houses -->
  <rect x="148" y="54" width="28" height="22" rx="2" fill="#FFFFFF" stroke="#CBD5E1"/>
  <path d="M144 55 L162 42 L180 55 Z" fill="#EA580C"/>
  <rect x="158" y="63" width="8" height="13" fill="#9A3412"/>
  <rect x="196" y="58" width="26" height="18" rx="2" fill="#FFFFFF" stroke="#CBD5E1"/>
  <path d="M192 59 L209 47 L226 59 Z" fill="#DC2626"/>
  <rect x="206" y="66" width="6" height="10" fill="#7C2D12"/>
  <rect x="240" y="60" width="22" height="16" rx="2" fill="#FFFFFF" stroke="#CBD5E1"/>
  <path d="M237 61 L251 50 L265 61 Z" fill="#D97706"/>
</svg>
"""

ICON_PATHS = {
    "dashboard": '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
    "complaints": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><line x1="9" y1="9" x2="15" y2="9"/><line x1="9" y1="13" x2="13" y2="13"/>',
    "certificates": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="13" y2="17"/>',
    "schemes": '<path d="M7 20h10"/><path d="M10 20c5.5-2.5.8-6.4 3-10"/><path d="M9.5 9.4c1.1.8 1.8 2.2 2.3 3.7-2 .4-3.5.4-4.8-.3-1.2-.6-2.3-1.9-3-4.2 2.8-.5 4.4 0 5.5.8z"/><path d="M14.1 6a7 7 0 0 0-1.1 4c1.9-.1 3.3-.6 4.3-1.4 1-1 1.6-2.3 1.7-4.6-2.7.1-4 1-4.9 2z"/>',
    "finance": '<rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/>',
    "works": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
    "waste": '<polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/>',
    "sabha": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "notices": '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
    "reports": '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>',
    "users": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
    "search": '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
    "sparkles": '<path d="M12 3l1.9 5.8L20 10.7l-6.1 1.9L12 18.5l-1.9-5.9L4 10.7l6.1-1.9z"/>',
    "bell": '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
}


def get_crest_pixmap(size: int = 44) -> QPixmap:
    return _svg_pixmap(CREST_LOGO_SVG, size, size)


def get_village_banner_pixmap(width: int = 340, height: int = 92) -> QPixmap:
    return _svg_pixmap(VILLAGE_BANNER_SVG, width, height)


def get_nav_icon(key: str, active: bool = False, size: int = 18) -> QIcon:
    color = "#15803D" if active else "#475569"
    return _svg_icon(ICON_PATHS.get(key, ICON_PATHS["dashboard"]), color=color, size=size)


def get_icon(name: str, color: str = "#1B7F4C", size: int = 18) -> QIcon:
    return _svg_icon(ICON_PATHS.get(name, ICON_PATHS["dashboard"]), color=color, size=size)


def get_icon_pixmap(name: str, color: str = "#1B7F4C", size: int = 20) -> QPixmap:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{ICON_PATHS.get(name, ICON_PATHS["dashboard"])}</svg>'
    )
    return _svg_pixmap(svg, size, size)
