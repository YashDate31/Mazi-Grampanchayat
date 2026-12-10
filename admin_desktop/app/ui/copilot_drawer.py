"""Collapsible Right Drawer: Admin AI Copilot with Rich Markdown-to-HTML Formatting."""

from __future__ import annotations

import html
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from app.i18n.translator import Translator
from app.services.ai.base import AIService


def _inline_md_to_html(text: str) -> str:
    """Safely convert inline markdown (**bold**, *italic*, `code`) into clean HTML."""
    escaped = html.escape(text)
    escaped = re.sub(r"`([^`]+)`", r"<code style='background:#E2E8F0;padding:1px 4px;border-radius:3px;font-family:Consolas,monospace;font-size:11px;'>\1</code>", escaped)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b style='color:#0F172A;'>\1</b>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"<i>\1</i>", escaped)
    return escaped


def _markdown_to_clean_html(md_text: str) -> str:
    """Convert LLM Markdown (headings, bullets, numbered lists, pipe tables, paragraphs) into crisp HTML."""
    lines = str(md_text or "").replace("\r\n", "\n").split("\n")
    out: list[str] = []
    in_ul = False
    in_ol = False
    table_rows: list[list[str]] = []

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def flush_table() -> None:
        nonlocal table_rows
        if not table_rows:
            return
        out.append(
            "<table width='100%' cellspacing='0' cellpadding='5' border='1' "
            "style='border-collapse:collapse;border-color:#CBD5E1;margin:6px 0;font-size:11.5px;background:#FFFFFF;'>"
        )
        for r_idx, cells in enumerate(table_rows):
            bg = "#ECFDF5" if r_idx == 0 else ("#FFFFFF" if r_idx % 2 == 1 else "#F8FAFC")
            tag = "th" if r_idx == 0 else "td"
            tds = "".join(
                f"<{tag} style='text-align:left;padding:4px 6px;color:#0F172A;'>{_inline_md_to_html(c)}</{tag}>"
                for c in cells
            )
            out.append(f"<tr style='background:{bg};'>{tds}</tr>")
        out.append("</table>")
        table_rows = []

    for raw in lines:
        s = raw.strip()
        # Markdown pipe table row
        if s.startswith("|") and s.endswith("|") and len(s) > 2:
            close_lists()
            cells = [c.strip() for c in s.strip("|").split("|")]
            # Skip separator row like |---|---|
            if all(re.fullmatch(r":?-{2,}:?", c or "---") for c in cells):
                continue
            table_rows.append(cells)
            continue
        flush_table()

        if not s:
            close_lists()
            continue

        # Headings (#, ##, ###)
        hm = re.match(r"^(#{1,4})\s+(.*)$", s)
        if hm:
            close_lists()
            out.append(
                f"<div style='font-weight:700;color:#065F46;font-size:12.5px;margin:8px 0 3px 0;'>"
                f"{_inline_md_to_html(hm.group(2))}</div>"
            )
            continue

        # Unordered bullet (-, *, •)
        bm = re.match(r"^(?:[-*•])\s+(.*)$", s)
        if bm:
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul style='margin:4px 0 4px 16px;padding:0;'>")
                in_ul = True
            out.append(f"<li style='margin:3px 0;line-height:1.4;'>{_inline_md_to_html(bm.group(1))}</li>")
            continue

        # Numbered bullet (1., 2.)
        nm = re.match(r"^(\d+)[.)]\s+(.*)$", s)
        if nm:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol style='margin:4px 0 4px 18px;padding:0;'>")
                in_ol = True
            out.append(f"<li style='margin:3px 0;line-height:1.4;'>{_inline_md_to_html(nm.group(2))}</li>")
            continue

        close_lists()
        out.append(f"<p style='margin:4px 0;line-height:1.45;'>{_inline_md_to_html(s)}</p>")

    flush_table()
    close_lists()
    return "".join(out) or html.escape(md_text)


class CopilotDrawer(QWidget):
    def __init__(self, ai_service: AIService, translator: Translator) -> None:
        super().__init__()
        self.ai_service = ai_service
        self.translator = translator
        self.setObjectName("CopilotDrawer")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(380)
        self.setVisible(False)
        self._history_html: list[str] = [
            "<div style='background:#EFF6FF;border:1px solid #BFDBFE;border-radius:10px;padding:10px;color:#1E293B;font-size:12.5px;line-height:1.45;'>"
            "<b>Namaskar!</b> Ask me anything about complaints, overdue SLAs, citizen wards, certificates, public works, or Panchayat funds in English or Marathi."
            "</div>"
        ]

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        hdr_row = QHBoxLayout()
        title = QLabel("✨ Admin AI Copilot")
        title.setStyleSheet("font-size: 15px; font-weight: 700; color: #065F46;")
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(30, 30)
        close_btn.setToolTip("Close Copilot")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(
            "QPushButton { background:#F1F5F9; color:#334155; border:1px solid #CBD5E1; border-radius:8px; font-weight:700; font-size:13px; padding:0px; }"
            "QPushButton:hover { background:#E2E8F0; color:#0F172A; }"
        )
        close_btn.clicked.connect(lambda: self.setVisible(False))
        hdr_row.addWidget(title)
        hdr_row.addStretch(1)
        hdr_row.addWidget(close_btn)
        root.addLayout(hdr_row)

        self.provider_lbl = QLabel(f"Engine: {self.ai_service.provider_name}")
        self.provider_lbl.setStyleSheet("font-size: 11px; color: #475569; font-weight: 600;")
        root.addWidget(self.provider_lbl)

        chips_lbl = QLabel("Quick Queries:")
        chips_lbl.setStyleSheet("font-size: 11.5px; font-weight: 600; color: #475569;")
        root.addWidget(chips_lbl)

        for prompt in (
            "Which ward has most pending complaints?",
            "List delayed works over ₹5 Lakh",
            "Summarize Panchayat funds & balance",
        ):
            btn = QPushButton(prompt)
            btn.setObjectName("AiBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, p=prompt: self._send_query(p))
            root.addWidget(btn)

        self.chat_view = QTextBrowser()
        self.chat_view.setOpenExternalLinks(False)
        self.chat_view.setStyleSheet(
            "QTextBrowser { background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 10px; padding: 8px; font-size: 12.5px; }"
        )
        self._render_chat()
        root.addWidget(self.chat_view, 1)

        in_row = QHBoxLayout()
        self.query_in = QLineEdit()
        self.query_in.setPlaceholderText("Ask in English or मराठी...")
        self.query_in.returnPressed.connect(lambda: self._send_query(self.query_in.text()))
        send_btn = QPushButton("Ask")
        send_btn.setObjectName("PrimaryBtn")
        send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        send_btn.clicked.connect(lambda: self._send_query(self.query_in.text()))
        in_row.addWidget(self.query_in, 1)
        in_row.addWidget(send_btn)
        root.addLayout(in_row)

    def _render_chat(self) -> None:
        self.chat_view.setHtml(
            "<html><body style='font-family: \"Nirmala UI\", \"Segoe UI\", sans-serif; color:#0F172A; margin:0; padding:2px;'>"
            + "".join(self._history_html)
            + "</body></html>"
        )
        bar = self.chat_view.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _send_query(self, text: str) -> None:
        q = text.strip()
        if not q:
            return
        self.query_in.clear()
        self._history_html.append(
            f"<div style='margin:8px 0 4px 24px;background:#065F46;color:#FFFFFF;border-radius:10px;padding:8px 10px;font-size:12.5px;'>"
            f"<b>You:</b> {html.escape(q)}</div>"
        )
        resp = self.ai_service.ask_copilot(q, lang=self.translator.lang)
        body_html = _markdown_to_clean_html(resp.answer_text)
        tools_note = (
            f"<div style='margin-top:6px;padding-top:4px;border-top:1px solid #E2E8F0;color:#64748B;font-size:10px;'>"
            f"⚡ {html.escape(', '.join(resp.tools_used))}</div>"
            if resp.tools_used
            else ""
        )
        self._history_html.append(
            f"<div style='margin:4px 0 8px 0;background:#FFFFFF;border:1px solid #CBD5E1;border-left:3px solid #1D4ED8;border-radius:10px;padding:9px 10px;font-size:12.5px;'>"
            f"<div style='font-size:11px;font-weight:700;color:#1D4ED8;margin-bottom:3px;'>✨ Copilot</div>"
            f"{body_html}{tools_note}</div>"
        )
        self._render_chat()
