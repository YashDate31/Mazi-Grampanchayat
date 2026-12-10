"""Collapsible Right Drawer: Admin AI Copilot."""

from __future__ import annotations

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


class CopilotDrawer(QWidget):
    def __init__(self, ai_service: AIService, translator: Translator) -> None:
        super().__init__()
        self.ai_service = ai_service
        self.translator = translator
        self.setObjectName("CopilotDrawer")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(360)
        self.setVisible(False)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        hdr_row = QHBoxLayout()
        title = QLabel("✨ Admin AI Copilot")
        title.setStyleSheet("font-size: 15px; font-weight: 700; color: #1D4ED8;")
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(28, 28)
        close_btn.setObjectName("SecondaryBtn")
        close_btn.clicked.connect(lambda: self.setVisible(False))
        hdr_row.addWidget(title)
        hdr_row.addStretch(1)
        hdr_row.addWidget(close_btn)
        root.addLayout(hdr_row)

        self.provider_lbl = QLabel(f"Engine: {self.ai_service.provider_name}")
        self.provider_lbl.setStyleSheet("font-size: 11px; color: #64748B;")
        root.addWidget(self.provider_lbl)

        # Quick prompt pills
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
        self.chat_view.setStyleSheet(
            "background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 10px; padding: 8px; font-size: 12.5px;"
        )
        self.chat_view.setHtml(
            "<p style='color:#475569;'><b>Namaskar!</b> Ask me anything about complaints, overdue SLAs, public works, or Panchayat funds in English or Marathi.</p>"
        )
        root.addWidget(self.chat_view, 1)

        in_row = QHBoxLayout()
        self.query_in = QLineEdit()
        self.query_in.setPlaceholderText("Ask in English or मराठी...")
        self.query_in.returnPressed.connect(lambda: self._send_query(self.query_in.text()))
        send_btn = QPushButton("Ask")
        send_btn.setObjectName("PrimaryBtn")
        send_btn.clicked.connect(lambda: self._send_query(self.query_in.text()))
        in_row.addWidget(self.query_in, 1)
        in_row.addWidget(send_btn)
        root.addLayout(in_row)

    def _send_query(self, text: str) -> None:
        q = text.strip()
        if not q:
            return
        self.query_in.clear()
        self.chat_view.append(f"<p style='margin-top:8px;'><b>You:</b> {q}</p>")
        resp = self.ai_service.ask_copilot(q, lang=self.translator.lang)
        tools_note = f"<br><span style='color:#64748B;font-size:10.5px;'>Tools: {', '.join(resp.tools_used)}</span>" if resp.tools_used else ""
        formatted = resp.answer_text.replace("\n", "<br>")
        self.chat_view.append(f"<div style='background:#EFF6FF;padding:8px;border-radius:8px;'><b>Copilot:</b><br>{formatted}{tools_note}</div>")
