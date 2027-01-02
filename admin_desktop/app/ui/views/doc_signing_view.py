"""Digital Document Signing Desk (Direct-on-Attachment Signing + Attestation PDF Option)."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QBuffer, QIODevice, QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QImage, QMouseEvent, QPainter, QPen
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabBar,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.config import EXPORTS_DIR
from app.db.models import UserSession
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.i18n.translator import Translator
from app.services.pdf_service import PDFReportService
from app.services.sms.sms_service import SMSService
from app.ui.components.kpi_card import KpiCard
from app.ui.components.smooth_scroll import SmoothScrollArea, make_page_scroll, reset_table
from app.ui.components.status_badge import badge_cell


class SignaturePadWidget(QWidget):
    """Compact standalone signature pad exporting transparent PNG base64."""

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


class DirectDocumentSignCanvas(QWidget):
    """Opens a citizen attachment (Image / PDF / Text) directly so officials sign right on it."""

    def __init__(self, doc_req: dict[str, Any], display_width: int = 720, parent=None) -> None:
        super().__init__(parent)
        self.doc_req = doc_req
        self.display_width = display_width
        self.pen_color = QColor("#1D4ED8")  # Official royal blue pen
        self.pen_width = 4
        self._page_idx = 0
        self._drawing = False
        self._last_pt = QPoint()

        self._base_pages: list[QImage] = self._load_attachment_pages(doc_req)
        self._ink_layers: list[QImage] = []
        self._undo_history: list[list[QImage]] = []
        for page in self._base_pages:
            layer = QImage(page.size(), QImage.Format.Format_ARGB32)
            layer.fill(Qt.GlobalColor.transparent)
            self._ink_layers.append(layer)
            self._undo_history.append([])

        self._sync_widget_size()

    def _load_attachment_pages(self, doc_req: dict[str, Any]) -> list[QImage]:
        orig_url = str(doc_req.get("original_doc_data_url") or "")
        # 1. PDF Attachment -> render pages via QPdfDocument
        if orig_url.startswith("data:application/pdf") and "," in orig_url:
            EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
            tmp_pdf = EXPORTS_DIR / f"_tmp_preview_{doc_req.get('request_no', 'doc')}.pdf"
            try:
                tmp_pdf.write_bytes(base64.b64decode(orig_url.split(",", 1)[1]))
                pdf_doc = QPdfDocument(self)
                pdf_doc.load(str(tmp_pdf))
                pages: list[QImage] = []
                for idx in range(max(1, pdf_doc.pageCount())):
                    pt_sz = pdf_doc.pagePointSize(idx)
                    scale = 2.0
                    target = QSize(max(600, int(pt_sz.width() * scale)), max(800, int(pt_sz.height() * scale)))
                    img = pdf_doc.render(idx, target)
                    if not img.isNull():
                        pages.append(img.convertToFormat(QImage.Format.Format_ARGB32))
                pdf_doc.close()
                if pages:
                    return pages
            except Exception:
                pass
            finally:
                try:
                    tmp_pdf.unlink(missing_ok=True)
                except Exception:
                    pass

        # 2. Image Attachment
        if orig_url.startswith("data:image/") and "," in orig_url:
            try:
                raw = base64.b64decode(orig_url.split(",", 1)[1])
                img = QImage()
                if img.loadFromData(raw) and not img.isNull():
                    if img.width() < 700:
                        img = img.scaledToWidth(760, Qt.TransformationMode.SmoothTransformation)
                    elif img.width() > 1600:
                        img = img.scaledToWidth(1600, Qt.TransformationMode.SmoothTransformation)
                    return [img.convertToFormat(QImage.Format.Format_ARGB32)]
            except Exception:
                pass

        # 3. Text file or text-only document fallback -> crisp A4 sheet with request details
        body_text = ""
        if orig_url.startswith("data:text/") and "," in orig_url:
            try:
                body_text = base64.b64decode(orig_url.split(",", 1)[1]).decode("utf-8", errors="replace")
            except Exception:
                body_text = ""

        sheet = QImage(820, 1020, QImage.Format.Format_ARGB32)
        sheet.fill(QColor("#FFFFFF"))
        p = QPainter(sheet)
        p.setPen(QPen(QColor("#CBD5E1"), 2))
        p.drawRect(18, 18, sheet.width() - 36, sheet.height() - 36)
        p.setPen(QColor("#065F46"))
        p.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        p.drawText(QRect(44, 42, 730, 44), Qt.AlignmentFlag.AlignLeft, f"Document: {doc_req.get('document_title', '')}")

        p.setPen(QColor("#334155"))
        p.setFont(QFont("Segoe UI", 11))
        meta_block = (
            f"Ref No: {doc_req.get('request_no', '')}   |   Requested Authority: {doc_req.get('signatory_role', 'Sarpanch')}\n"
            f"Citizen: {doc_req.get('citizen_name', '')}   |   Ward: {doc_req.get('ward', 1)}   |   Phone: {doc_req.get('citizen_phone', '')}\n"
            f"File: {doc_req.get('original_doc_name') or 'Citizen Letter / Application'}\n\n"
            f"Citizen Notes:\n{doc_req.get('citizen_notes') or '-'}\n\n"
            f"{body_text[:2000]}"
        )
        p.drawText(QRect(44, 96, 730, 760), Qt.TextFlag.TextWordWrap, meta_block)
        p.setPen(QPen(QColor("#94A3B8"), 1, Qt.PenStyle.DashLine))
        p.drawLine(44, 880, 770, 880)
        p.setPen(QColor("#64748B"))
        p.setFont(QFont("Segoe UI", 10))
        p.drawText(QRect(44, 890, 730, 40), Qt.AlignmentFlag.AlignLeft, f"Space for {doc_req.get('signatory_role', 'Official')} Direct Signature & Seal:")
        p.end()
        return [sheet]

    @property
    def page_count(self) -> int:
        return len(self._base_pages)

    @property
    def current_page(self) -> int:
        return self._page_idx

    def set_page(self, idx: int) -> None:
        if 0 <= idx < len(self._base_pages):
            self._page_idx = idx
            self._sync_widget_size()
            self.update()

    def _sync_widget_size(self) -> None:
        base = self._base_pages[self._page_idx]
        ratio = base.height() / max(1, base.width())
        self.setFixedSize(self.display_width, max(320, int(self.display_width * ratio)))

    def has_any_ink(self) -> bool:
        return any(bool(hist) for hist in self._undo_history)

    def undo(self) -> None:
        hist = self._undo_history[self._page_idx]
        if hist:
            self._ink_layers[self._page_idx] = hist.pop()
            self.update()

    def clear_page(self) -> None:
        self._undo_history[self._page_idx].append(self._ink_layers[self._page_idx].copy())
        self._ink_layers[self._page_idx].fill(Qt.GlobalColor.transparent)
        self.update()

    def _widget_to_canvas(self, pos: QPoint) -> QPoint:
        base = self._base_pages[self._page_idx]
        sx = base.width() / max(1, self.width())
        sy = base.height() / max(1, self.height())
        return QPoint(int(pos.x() * sx), int(pos.y() * sy))

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(self.rect(), self._base_pages[self._page_idx])
        p.drawImage(self.rect(), self._ink_layers[self._page_idx])
        p.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._undo_history[self._page_idx].append(self._ink_layers[self._page_idx].copy())
            self._drawing = True
            self._last_pt = self._widget_to_canvas(event.position().toPoint())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drawing:
            pt = self._widget_to_canvas(event.position().toPoint())
            layer = self._ink_layers[self._page_idx]
            scale = max(1.0, layer.width() / max(1, self.width()))
            p = QPainter(layer)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(self.pen_color, self.pen_width * scale, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawLine(self._last_pt, pt)
            p.end()
            self._last_pt = pt
            self.update()

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        self._drawing = False

    def export_ink_layers_b64(self) -> dict[int, str]:
        out: dict[int, str] = {}
        for idx, layer in enumerate(self._ink_layers):
            if self._undo_history[idx]:
                buf = QBuffer()
                buf.open(QIODevice.OpenModeFlag.WriteOnly)
                layer.save(buf, "PNG")
                out[idx] = "data:image/png;base64," + base64.b64encode(bytes(buf.data())).decode("ascii")
        return out

    def export_composited_current_page_b64(self) -> str:
        base = self._base_pages[self._page_idx].copy()
        p = QPainter(base)
        p.drawImage(0, 0, self._ink_layers[self._page_idx])
        p.end()
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        base.save(buf, "PNG")
        return "data:image/png;base64," + base64.b64encode(bytes(buf.data())).decode("ascii")


class SignDocumentDialog(QDialog):
    def __init__(self, doc_req: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.doc_req = doc_req
        self.decision: str = ""
        self.setWindowTitle(f"Sign Directly on Attachment — {doc_req['request_no']}")
        self.resize(820, 780)

        root = QVBoxLayout(self)
        root.setSpacing(8)

        hdr = QLabel(f"<b>{doc_req['request_no']} — {doc_req['document_title']}</b>  "
                     f"<span style='color:#475569;font-size:12px;'>({doc_req['citizen_name']} • Ward {doc_req.get('ward', 1)} • Role: {doc_req.get('signatory_role', 'Sarpanch')})</span>")
        hdr.setWordWrap(True)
        hdr.setStyleSheet("font-size:14.5px; color:#065F46;")
        root.addWidget(hdr)

        # Toolbar: Ink color, Brush width, Undo, Clear, Page nav, Original download
        tools = QHBoxLayout()
        tools.setSpacing(6)
        tools.addWidget(QLabel("<b>Pen:</b>"))
        self.ink_combo = QComboBox()
        self.ink_combo.addItem("Blue Official Ink", "#1D4ED8")
        self.ink_combo.addItem("Black Ink", "#0F172A")
        self.ink_combo.addItem("Green Seal Ink", "#065F46")
        self.ink_combo.currentIndexChanged.connect(self._update_pen)
        tools.addWidget(self.ink_combo)

        self.width_combo = QComboBox()
        self.width_combo.addItem("Fine (3px)", 3)
        self.width_combo.addItem("Medium (4px)", 4)
        self.width_combo.addItem("Bold (6px)", 6)
        self.width_combo.setCurrentIndex(1)
        self.width_combo.currentIndexChanged.connect(self._update_pen)
        tools.addWidget(self.width_combo)

        undo_btn = QPushButton("↩ Undo")
        undo_btn.setObjectName("SecondaryBtn")
        undo_btn.clicked.connect(lambda: self.canvas.undo())
        tools.addWidget(undo_btn)

        clr_btn = QPushButton("🗑 Clear")
        clr_btn.setObjectName("SecondaryBtn")
        clr_btn.clicked.connect(lambda: self.canvas.clear_page())
        tools.addWidget(clr_btn)

        tools.addStretch(1)
        self.page_lbl = QLabel()
        self.prev_pg = QPushButton("◀")
        self.prev_pg.setObjectName("SecondaryBtn")
        self.prev_pg.clicked.connect(lambda: self._step_page(-1))
        self.next_pg = QPushButton("▶")
        self.next_pg.setObjectName("SecondaryBtn")
        self.next_pg.clicked.connect(lambda: self._step_page(1))
        tools.addWidget(self.prev_pg)
        tools.addWidget(self.page_lbl)
        tools.addWidget(self.next_pg)

        if str(doc_req.get("original_doc_data_url") or ""):
            save_btn = QPushButton("💾 Original")
            save_btn.setObjectName("SecondaryBtn")
            save_btn.clicked.connect(self._save_original_attachment)
            tools.addWidget(save_btn)
        root.addLayout(tools)

        # Open attachment directly inside scrollable signing canvas
        scroll = SmoothScrollArea()
        scroll.setMinimumHeight(400)
        scroll.setStyleSheet("QScrollArea { background: #E2E8F0; border: 1px solid #CBD5E1; border-radius: 8px; }")
        self.canvas = DirectDocumentSignCanvas(doc_req, display_width=730, parent=self)
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(14, 14, 14, 14)
        wl.addWidget(self.canvas, alignment=Qt.AlignmentFlag.AlignHCenter)
        scroll.setWidget(wrap)
        root.addWidget(scroll, 1)
        self._refresh_page_indicator()

        # Mode option + Seal option + Remarks
        opt_row = QHBoxLayout()
        opt_row.addWidget(QLabel("<b>Output Format:</b>"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Signed Attachment Directly (Recommended)", "direct")
        self.mode_combo.addItem("Formal Attestation Summary PDF (Separate Sheet)", "summary")
        opt_row.addWidget(self.mode_combo, 1)

        self.seal_chk = QCheckBox("Stamp Official QR / E-Sign Seal Footer")
        self.seal_chk.setChecked(True)
        opt_row.addWidget(self.seal_chk)
        root.addLayout(opt_row)

        self.remarks = QTextEdit()
        self.remarks.setPlaceholderText("Official endorsement / remarks (optional)...")
        self.remarks.setFixedHeight(48)
        root.addWidget(self.remarks)

        btns = QHBoxLayout()
        btns.addStretch(1)
        rej_btn = QPushButton("❌ Reject")
        rej_btn.setObjectName("SecondaryBtn")
        rej_btn.clicked.connect(self._reject)
        sign_btn = QPushButton("✍️ Complete Sign && Send to Villager")
        sign_btn.setObjectName("PrimaryBtn")
        sign_btn.clicked.connect(self._sign)
        btns.addWidget(rej_btn)
        btns.addWidget(sign_btn)
        root.addLayout(btns)

    def _update_pen(self) -> None:
        self.canvas.pen_color = QColor(self.ink_combo.currentData())
        self.canvas.pen_width = int(self.width_combo.currentData())

    def _step_page(self, delta: int) -> None:
        self.canvas.set_page(self.canvas.current_page + delta)
        self._refresh_page_indicator()

    def _refresh_page_indicator(self) -> None:
        cnt = self.canvas.page_count
        self.page_lbl.setText(f"Page {self.canvas.current_page + 1}/{cnt}")
        show_nav = cnt > 1
        self.prev_pg.setVisible(show_nav)
        self.next_pg.setVisible(show_nav)
        self.page_lbl.setVisible(show_nav)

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
        if not self.canvas.has_any_ink() and self.mode_combo.currentData() == "direct":
            res = QMessageBox.question(
                self,
                "No Hand-Drawn Signature",
                "You haven't drawn a signature directly on the document yet. Proceed with Official E-Sign Seal stamp only?",
            )
            if res != QMessageBox.StandardButton.Yes:
                return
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
        translator: Translator | None = None,
    ) -> None:
        super().__init__()
        self.repo = repo
        self.pdf_service = pdf_service
        self.sms_service = sms_service
        self.session = session
        self.notify_cb = notify_cb
        self.on_data_changed = on_data_changed
        self.translator = translator
        self._status_filter = "All"

        root = make_page_scroll(self)
        self.crumb_lbl = QLabel("🏠 Dashboard  ›  Digital Document Signing Desk")
        self.crumb_lbl.setObjectName("Breadcrumb")
        root.addWidget(self.crumb_lbl)

        hdr = QHBoxLayout()
        hdr_col = QVBoxLayout()
        self.title_lbl = QLabel("Digital Document Signing Desk (E-Sign)")
        self.title_lbl.setObjectName("PageTitle")
        self.sub_lbl = QLabel("Open citizen attachments directly, draw Sarpanch / Gram Sevak / Talathi signature on them, & return signed files")
        self.sub_lbl.setObjectName("PageSubtitle")
        hdr_col.addWidget(self.title_lbl)
        hdr_col.addWidget(self.sub_lbl)
        hdr.addLayout(hdr_col, 1)

        ref_btn = QPushButton("🔄 Refresh")
        ref_btn.setObjectName("SecondaryBtn")
        ref_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ref_btn.clicked.connect(self.refresh)

        self.new_btn = QPushButton("+ New E-Sign Document")
        self.new_btn.setObjectName("PrimaryBtn")
        self.new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_btn.clicked.connect(self._create_offline_request)

        hdr.addWidget(ref_btn)
        hdr.addWidget(self.new_btn)
        root.addLayout(hdr)
        if self.translator:
            tr = self.translator
            def _retranslate(_lang: str = "") -> None:
                self.crumb_lbl.setText(tr.tr("doc_signing_crumb"))
                self.title_lbl.setText(tr.tr("doc_signing_title"))
                self.sub_lbl.setText(tr.tr("doc_signing_subtitle"))
                self.new_btn.setText(tr.tr("doc_signing_add"))
            tr.language_changed.connect(_retranslate)
            _retranslate()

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
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(420)
        self.table.setHorizontalHeaderLabels([
            "Ref No", "Citizen", "Document Title", "Signatory Role", "Date", "Status", "Action"
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 126)
        self.table.setColumnWidth(1, 175)
        self.table.setColumnWidth(3, 155)
        self.table.setColumnWidth(4, 108)
        self.table.setColumnWidth(5, 112)
        self.table.setColumnWidth(6, 184)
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
        reset_table(self.table)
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
            btn = QPushButton("✍️ Open && Sign" if r["status"] == "Pending" else "👁️ View / Re-Sign")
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
            signer_role = doc_req.get("signatory_role") or self.session.role_display
            ink_layers = dlg.canvas.export_ink_layers_b64()
            if dlg.mode_combo.currentData() == "direct":
                _, signed_data_url, sig_hash = self.pdf_service.sign_directly_on_attachment(
                    village=village,
                    doc_req=doc_req,
                    signed_by=self.session.full_name,
                    signer_role=signer_role,
                    ink_layers_b64=ink_layers,
                    composited_page_b64=dlg.canvas.export_composited_current_page_b64(),
                    add_seal_footer=dlg.seal_chk.isChecked(),
                    official_remarks=remarks,
                )
            else:
                _, signed_data_url, sig_hash = self.pdf_service.generate_signed_document_pdf(
                    village=village,
                    doc_req=doc_req,
                    signed_by=self.session.full_name,
                    signer_role=signer_role,
                    official_remarks=remarks,
                    signature_b64=ink_layers.get(dlg.canvas.current_page, ""),
                )

            self.repo.complete_sign_request(
                doc_req["id"],
                status="Signed",
                signed_by_name=self.session.full_name,
                official_remarks=remarks or "Digitally signed directly on attachment",
                signed_doc_data_url=signed_data_url,
                signature_hash=sig_hash,
            )
            hdr = f"ग्रामपंचायत {village.get('village_name_mr', 'अवसरी खुर्द')}"
            sms_res = self.sms_service._dispatch(
                doc_req["citizen_phone"],
                f"【{hdr}】\nदस्तऐवज ई-स्वाक्षरी पूर्ण!\nसंदर्भ क्र.: {doc_req['request_no']}\nपोर्टलवरून स्वाक्षरी केलेले दस्तऐवज डाउनलोड करा.",
                "doc_signed",
                "document_sign_requests",
                doc_req["id"],
            )
            if sms_res.success:
                self.notify_cb(f"{doc_req['request_no']} signed & SMS sent ({sms_res.adapter_name})!", "success")
            else:
                self.notify_cb(f"{doc_req['request_no']} signed, but SMS failed ({sms_res.adapter_name}): {sms_res.detail}", "warning")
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

    def _create_offline_request(self) -> None:
        """Let officials upload a physical walk-in citizen document directly for E-Sign."""
        import mimetypes

        dlg = QDialog(self)
        dlg.setWindowTitle("Log Offline Document for Direct E-Sign")
        dlg.setMinimumWidth(460)
        lay = QVBoxLayout(dlg)
        form = QFormLayout()
        c_name = QLineEdit()
        c_phone = QLineEdit("+91 ")
        c_ward = QSpinBox()
        c_ward.setRange(1, 10)
        doc_title = QLineEdit()
        doc_title.setPlaceholderText("e.g., Farm Road NOC / Bonafide Letter")
        role_cb = QComboBox()
        role_cb.addItems(["Sarpanch", "Gram Sevak", "Talathi", "Sarpanch & Gram Sevak"])
        chosen: dict[str, str] = {"name": "", "url": ""}
        file_lbl = QLabel("No attachment selected (PDF / Image)")
        file_lbl.setStyleSheet("color:#475569; font-size:11.5px;")
        pick = QPushButton("📎 Attach PDF / Image")
        pick.setObjectName("SecondaryBtn")

        def _pick() -> None:
            path, _ = QFileDialog.getOpenFileName(dlg, "Select Document", "", "Documents (*.pdf *.png *.jpg *.jpeg *.webp)")
            if not path:
                return
            p = Path(path)
            mime, _ = mimetypes.guess_type(str(p))
            raw = p.read_bytes()
            chosen["name"] = p.name
            chosen["url"] = f"data:{mime or 'application/octet-stream'};base64," + base64.b64encode(raw).decode("ascii")
            file_lbl.setText(f"{p.name} ({len(raw) / 1024:.1f} KB)")

        pick.clicked.connect(_pick)
        f_row = QHBoxLayout()
        f_row.addWidget(file_lbl, 1)
        f_row.addWidget(pick)

        form.addRow("Citizen Name *:", c_name)
        form.addRow("Mobile:", c_phone)
        form.addRow("Ward:", c_ward)
        form.addRow("Document Title *:", doc_title)
        form.addRow("Signatory Role:", role_cb)
        form.addRow("File Attachment:", f_row)
        lay.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.setObjectName("SecondaryBtn")
        cancel.clicked.connect(dlg.reject)
        save = QPushButton("Create Request")
        save.setObjectName("PrimaryBtn")

        def _submit() -> None:
            if not c_name.text().strip() or not doc_title.text().strip():
                QMessageBox.warning(dlg, "Required", "Citizen name and document title are required.")
                return
            dlg.accept()

        save.clicked.connect(_submit)
        btns.addWidget(cancel)
        btns.addWidget(save)
        lay.addLayout(btns)

        if dlg.exec() == QDialog.DialogCode.Accepted:
            created = self.repo.create_sign_request({
                "citizen_name": c_name.text().strip(),
                "citizen_phone": c_phone.text().strip(),
                "ward": c_ward.value(),
                "document_title": doc_title.text().strip(),
                "signatory_role": role_cb.currentText(),
                "original_doc_name": chosen["name"],
                "original_doc_data_url": chosen["url"],
            })
            self.refresh()
            self.on_data_changed()
            self.notify_cb(f"Added E-Sign request {created['request_no']}.", "success")
