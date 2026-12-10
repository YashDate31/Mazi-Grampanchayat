"""Digital Document Signing Desk (Sarpanch / Gram Sevak / Talathi E-Sign & Seal)."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QBuffer, QIODevice, QPoint, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabBar,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.db.models import UserSession
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.services.pdf_service import PDFReportService
from app.services.sms.sms_service import SMSService
from app.ui.components.kpi_card import KpiCard
from app.ui.components.photo_lightbox import PhotoLightbox, pixmap_from_src
from app.ui.components.smooth_scroll import make_page_scroll
from app.ui.components.status_badge import badge_cell


class SignaturePadWidget(QWidget):
    """Smooth mouse-drawn digital signature pad exporting transparent PNG base64."""

    def __init__(self, width: int = 420, height: int = 120, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(width, height)
        self._img = QImage(width, height, QImage.Format.Format_ARGB32)
        self._img.fill(Qt.GlobalColor.transparent)
        self._drawing = False
        self._has_strokes = False
        self._last_pt = QPoint()

    def clear(self) -> None:
        self._img.fill(Qt.GlobalColor.transparent)
        self._has_strokes = False
        self.update()

    @property
    def has_signature(self) -> bool:
        return self._has_strokes

    def to_data_url(self) -> str:
        if not self._has_strokes:
            return ""
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        self._img.save(buf, "PNG")
        return "data:image/png;base64," + base64.b64encode(bytes(buf.data())).decode("ascii")

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#CBD5E1"), 1, Qt.PenStyle.DashLine))
        p.drawRect(0, 0, self.width() - 1, self.height() - 1)
        if not self._has_strokes:
            p.setPen(QColor("#94A3B8"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Draw Official Signature Here (Mouse / Stylus)")
        p.drawImage(0, 0, self._img)
        p.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drawing = True
            self._last_pt = event.position().toPoint()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drawing:
            pt = event.position().toPoint()
            p = QPainter(self._img)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor("#0F172A"), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(self._last_pt, pt)
            p.end()
            self._last_pt = pt
            self._has_strokes = True
            self.update()

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        self._drawing = False


class SignDocumentDialog(QDialog):
    def __init__(self, doc_req: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.doc_req = doc_req
        self.decision: str = ""
        self.setWindowTitle(f"Digital E-Sign — {doc_req['request_no']}")
        self.setMinimumWidth(560)

        root = QVBoxLayout(self)
        root.setSpacing(10)

        hdr = QLabel(f"<b>{doc_req['request_no']} — {doc_req['document_title']}</b>")
        hdr.setStyleSheet("font-size:15px; color:#065F46;")
        root.addWidget(hdr)

        meta = QLabel(
            f"Citizen: <b>{doc_req['citizen_name']}</b> (Ward {doc_req.get('ward', 1)} • {doc_req['citizen_phone']})<br>"
            f"Requested Authority: <b>{doc_req.get('signatory_role', 'Sarpanch')}</b><br>"
            f"File: {doc_req.get('original_doc_name') or 'No attachment'}<br>"
            f"Notes: {doc_req.get('citizen_notes') or '-'}"
        )
        meta.setWordWrap(True)
        meta.setStyleSheet("background:#F8FAFC; border:1px solid #E2E8F0; border-radius:8px; padding:10px;")
        root.addWidget(meta)

        orig_data = str(doc_req.get("original_doc_data_url") or "")
        if orig_data:
            att_row = QHBoxLayout()
            pix = pixmap_from_src(orig_data)
            if pix:
                view_btn = QPushButton("🔍 Preview Citizen Document")
                view_btn.setObjectName("SecondaryBtn")
                view_btn.clicked.connect(
                    lambda: PhotoLightbox(orig_data, f"Document — {doc_req['document_title']}", self).exec()
                )
                att_row.addWidget(view_btn)
            save_btn = QPushButton("💾 Download Citizen Attachment")
            save_btn.setObjectName("SecondaryBtn")
            save_btn.clicked.connect(self._save_original_attachment)
            att_row.addWidget(save_btn)
            att_row.addStretch(1)
            root.addLayout(att_row)

        root.addWidget(QLabel("<b>Official Digital Signature (Optional hand-drawn + QR SHA-256 Stamp):</b>"))
        self.sig_pad = SignaturePadWidget(500, 115, self)
        root.addWidget(self.sig_pad)

        clr_row = QHBoxLayout()
        clr_btn = QPushButton("Clear Signature")
        clr_btn.setObjectName("SecondaryBtn")
        clr_btn.clicked.connect(self.sig_pad.clear)
        clr_row.addWidget(clr_btn)
        clr_row.addStretch(1)
        root.addLayout(clr_row)

        self.remarks = QTextEdit()
        self.remarks.setPlaceholderText("Official remarks / endorsement note (e.g., Verified against village records & approved)...")
        self.remarks.setFixedHeight(60)
        root.addWidget(self.remarks)

        btns = QHBoxLayout()
        btns.addStretch(1)
        rej_btn = QPushButton("❌ Reject")
        rej_btn.setObjectName("SecondaryBtn")
        rej_btn.clicked.connect(self._reject)
        sign_btn = QPushButton("✍️ Digitally Sign & Send PDF")
        sign_btn.setObjectName("PrimaryBtn")
        sign_btn.clicked.connect(self._sign)
        btns.addWidget(rej_btn)
        btns.addWidget(sign_btn)
        root.addLayout(btns)

    def _save_original_attachment(self) -> None:
        raw_url = str(self.doc_req.get("original_doc_data_url") or "")
        if "," not in raw_url:
            return
        name = self.doc_req.get("original_doc_name") or f"{self.doc_req['request_no']}.bin"
        dest, _ = QFileDialog.getSaveFileName(self, "Save Citizen Document", name)
        if not dest:
            return
        Path(dest).write_bytes(base64.b64decode(raw_url.split(",", 1)[1]))

    def _sign(self) -> None:
        self.decision = "Signed"
        self.accept()

    def _reject(self) -> None:
        if not self.remarks.toPlainText().strip():
            self.remarks.setPlainText("Document incomplete or signature criteria not met.")
        self.decision = "Rejected"
        self.accept()


class DocSigningView(QWidget):
    def __init__(
        self,
        repo: ScaffoldRepositories,
        pdf_service: PDFReportService,
        sms_service: SMSService,
        session: UserSession,
        notify_cb: Callable[[str, str], None],
        on_data_changed: Callable[[], None],
    ) -> None:
        super().__init__()
        self.repo = repo
        self.pdf_service = pdf_service
        self.sms_service = sms_service
        self.session = session
        self.notify_cb = notify_cb
        self.on_data_changed = on_data_changed
        self._status_filter = "All"

        root = make_page_scroll(self)
        crumb = QLabel("🏠 Dashboard  ›  Digital Document Signing Desk")
        crumb.setObjectName("Breadcrumb")
        root.addWidget(crumb)

        title = QLabel("Digital Document Signing Desk (E-Sign)")
        title.setObjectName("PageTitle")
        sub = QLabel("Villagers submit documents needing Sarpanch, Gram Sevak, or Talathi digital signature & QR attestation")
        sub.setObjectName("PageSubtitle")
        root.addWidget(title)
        root.addWidget(sub)

        kpi_row = QHBoxLayout()
        self.kpi_total = KpiCard("Total Requests", "0", "", "#0F172A", "doc_signing", "#F8FAFC")
        self.kpi_pend = KpiCard("Awaiting Signature", "0", "", "#D97706", "doc_signing", "#FFFBEB")
        self.kpi_signed = KpiCard("Digitally Signed", "0", "", "#16A34A", "doc_signing", "#F0FDF4")
        self.kpi_rej = KpiCard("Rejected", "0", "", "#DC2626", "doc_signing", "#FEF2F2")
        for c in (self.kpi_total, self.kpi_pend, self.kpi_signed, self.kpi_rej):
            kpi_row.addWidget(c, 1)
        root.addLayout(kpi_row)

        bar = QHBoxLayout()
        self.tabs = QTabBar()
        for t in ("All", "Pending", "Signed", "Rejected"):
            self.tabs.addTab(t)
        self.tabs.currentChanged.connect(self._on_tab)
        bar.addWidget(self.tabs)
        bar.addStretch(1)
        root.addLayout(bar)

        self.table = QTableWidget(0, 7)
        self.table.setShowGrid(False)
        self.table.setMinimumHeight(420)
        self.table.setHorizontalHeaderLabels([
            "Ref No", "Citizen", "Document Title", "Signatory Role", "Date", "Status", "Action"
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(5, 110)
        self.table.setColumnWidth(6, 175)
        root.addWidget(self.table)
        self.refresh()

    def _on_tab(self, idx: int) -> None:
        self._status_filter = ("All", "Pending", "Signed", "Rejected")[idx]
        self.refresh()

    def refresh(self) -> None:
        all_rows = self.repo.list_sign_requests()
        self.kpi_total.update_data("Total Requests", str(len(all_rows)), "All submissions")
        self.kpi_pend.update_data("Awaiting Signature", str(sum(1 for r in all_rows if r["status"] == "Pending")), "Needs review")
        self.kpi_signed.update_data("Digitally Signed", str(sum(1 for r in all_rows if r["status"] == "Signed")), "Delivered to citizen")
        self.kpi_rej.update_data("Rejected", str(sum(1 for r in all_rows if r["status"] == "Rejected")), "Returned")

        rows = self.repo.list_sign_requests(self._status_filter)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setRowHeight(i, 60)
            self.table.setItem(i, 0, QTableWidgetItem(r["request_no"]))
            cit_lbl = QLabel(f"<b>{r['citizen_name']}</b> (W{r.get('ward', 1)})<br><span style='color:#64748B;font-size:11px;'>{r['citizen_phone']}</span>")
            cit_lbl.setContentsMargins(4, 2, 4, 2)
            self.table.setCellWidget(i, 1, cit_lbl)
            self.table.setItem(i, 2, QTableWidgetItem(r["document_title"]))
            self.table.setItem(i, 3, QTableWidgetItem(r["signatory_role"]))
            self.table.setItem(i, 4, QTableWidgetItem(r["created_at"][:10]))
            self.table.setCellWidget(i, 5, badge_cell(r["status"]))

            wrap = QWidget()
            wl = QHBoxLayout(wrap)
            wl.setContentsMargins(4, 4, 4, 4)
            btn = QPushButton("✍️ Review & Sign" if r["status"] == "Pending" else "👁️ View / Re-Sign")
            btn.setObjectName("PrimaryBtn" if r["status"] == "Pending" else "SecondaryBtn")
            btn.clicked.connect(lambda _=False, row=r: self._open_sign_dialog(row))
            wl.addWidget(btn)
            self.table.setCellWidget(i, 6, wrap)

    def _open_sign_dialog(self, doc_req: dict[str, Any]) -> None:
        dlg = SignDocumentDialog(doc_req, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        remarks = dlg.remarks.toPlainText().strip()
        if dlg.decision == "Signed":
            village = self.repo.get_village_profile()
            _, pdf_b64, sig_hash = self.pdf_service.generate_signed_document_pdf(
                village=village,
                doc_req=doc_req,
                signed_by=self.session.full_name,
                signer_role=doc_req.get("signatory_role") or self.session.role_display,
                official_remarks=remarks,
                signature_b64=dlg.sig_pad.to_data_url(),
            )
            self.repo.complete_sign_request(
                doc_req["id"],
                status="Signed",
                signed_by_name=self.session.full_name,
                official_remarks=remarks or "Digitally signed & verified",
                signed_doc_data_url=pdf_b64,
                signature_hash=sig_hash,
            )
            hdr = f"ग्रामपंचायत {village.get('village_name_mr', 'अवसरी खुर्द')}"
            self.sms_service._dispatch(
                doc_req["citizen_phone"],
                f"【{hdr}】\nदस्तऐवज ई-स्वाक्षरी पूर्ण!\nसंदर्भ क्र.: {doc_req['request_no']}\nपोर्टलवरून PDF डाउनलोड करा.",
                "doc_signed",
                "document_sign_requests",
                doc_req["id"],
            )
            self.notify_cb(f"{doc_req['request_no']} digitally signed & sent to citizen!", "success")
        else:
            self.repo.complete_sign_request(
                doc_req["id"],
                status="Rejected",
                signed_by_name=self.session.full_name,
                official_remarks=remarks,
            )
            self.notify_cb(f"{doc_req['request_no']} rejected.", "warning")
        self.refresh()
        self.on_data_changed()
