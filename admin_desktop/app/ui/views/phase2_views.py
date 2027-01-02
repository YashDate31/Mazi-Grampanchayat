"""Phase 2-3 Complete Modules: Certificates, Finance (with Charts), Waste, Gram Sabha & Users."""

from __future__ import annotations

import base64
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabBar,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.db.models import UserSession
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.i18n.translator import Translator
from app.services.pdf_service import PDFReportService
from app.services.sms.sms_service import SMSService
from app.ui.components.charts import CategoryExpenseDonutWidget, FinanceTrendChartWidget
from app.ui.components.kpi_card import KpiCard
from app.ui.components.photo_lightbox import PhotoLightbox, pixmap_from_src
from app.ui.components.smooth_scroll import SmoothScrollArea, make_page_scroll, reset_table
from app.ui.components.status_badge import badge_cell
from app.ui.views.doc_signing_view import SignaturePadWidget


def _crumb_and_header(
    crumb_text: str,
    title: str,
    subtitle: str,
    btn_text: str | None = None,
    btn_cb=None,
    translator: Translator | None = None,
    keys: tuple[str, str, str, str | None] | None = None,
) -> tuple[QVBoxLayout, QPushButton | None]:
    wrap = QVBoxLayout()
    wrap.setSpacing(6)
    crumb = QLabel(translator.tr(keys[0]) if (translator and keys) else crumb_text)
    crumb.setObjectName("Breadcrumb")
    wrap.addWidget(crumb)

    hdr = QHBoxLayout()
    col = QVBoxLayout()
    t = QLabel(translator.tr(keys[1]) if (translator and keys) else title)
    t.setObjectName("PageTitle")
    s = QLabel(translator.tr(keys[2]) if (translator and keys) else subtitle)
    s.setObjectName("PageSubtitle")
    col.addWidget(t)
    col.addWidget(s)
    hdr.addLayout(col, 1)

    btn = None
    if btn_text and btn_cb:
        btn = QPushButton(translator.tr(keys[3]) if (translator and keys and keys[3]) else btn_text)
        btn.setObjectName("PrimaryBtn")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(btn_cb)
        hdr.addWidget(btn)
    wrap.addLayout(hdr)
    if translator and keys:
        def _retranslate(_lang: str = "") -> None:
            crumb.setText(translator.tr(keys[0]))
            t.setText(translator.tr(keys[1]))
            s.setText(translator.tr(keys[2]))
            if btn and keys[3]:
                btn.setText(translator.tr(keys[3]))
        translator.language_changed.connect(_retranslate)
    return wrap, btn


# ============================================================================
# 1. CERTIFICATE MANAGEMENT
# ============================================================================
class NewCertificateDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("New Certificate Application")
        self.setMinimumWidth(440)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit()
        self.phone = QLineEdit()
        self.phone.setPlaceholderText("+91 9876543210")
        self.ward = QSpinBox()
        self.ward.setRange(1, 10)
        self.ctype = QComboBox()
        self.ctype.addItems([
            "Birth Certificate", "Death Certificate", "Domicile Certificate",
            "Income Certificate", "Residence Certificate", "Marriage Certificate",
        ])
        self.docs = QLineEdit("Aadhaar Copy, Residence Proof")
        self.remarks = QLineEdit()

        form.addRow("Applicant Name *:", self.name)
        form.addRow("Phone *:", self.phone)
        form.addRow("Ward:", self.ward)
        form.addRow("Certificate Type:", self.ctype)
        form.addRow("Verified Docs (Text):", self.docs)
        form.addRow("Remarks:", self.remarks)
        root.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch(1)
        c = QPushButton("Cancel")
        c.setObjectName("SecondaryBtn")
        c.clicked.connect(self.reject)
        s = QPushButton("Submit Application")
        s.setObjectName("PrimaryBtn")
        s.clicked.connect(self._save)
        btns.addWidget(c)
        btns.addWidget(s)
        root.addLayout(btns)

    def _save(self) -> None:
        if not self.name.text().strip() or not self.phone.text().strip():
            QMessageBox.warning(self, "Required", "Applicant name and phone are required.")
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "applicant_name": self.name.text().strip(),
            "applicant_phone": self.phone.text().strip(),
            "ward": self.ward.value(),
            "certificate_type": self.ctype.currentText(),
            "docs": [d.strip() for d in self.docs.text().split(",") if d.strip()],
            "remarks": self.remarks.text().strip() or "Submitted at Panchayat counter",
        }


class CertificateVerifyDialog(QDialog):
    """Inspect villager supporting documents, verify/reject each, digitally sign, & issue official PDF."""

    def __init__(self, cert: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.cert = cert
        self.decision = ""
        self.setWindowTitle(f"Verify & Issue Certificate — {cert['application_no']}")
        self.setMinimumWidth(580)

        root = QVBoxLayout(self)
        root.setSpacing(10)

        info = QLabel(
            f"<b>{cert['application_no']} — {cert['certificate_type']}</b><br>"
            f"Applicant: <b>{cert['applicant_name']}</b> (Ward {cert.get('ward', '-')} • {cert['applicant_phone']})<br>"
            f"Declared Checklist: {', '.join(cert.get('docs') or [])}"
        )
        info.setWordWrap(True)
        info.setStyleSheet("background:#F8FAFC; border:1px solid #CBD5E1; border-radius:8px; padding:10px;")
        root.addWidget(info)

        uploaded = list(cert.get("uploaded_docs") or [])
        self._doc_combos: list[tuple[dict[str, Any], QComboBox]] = []
        root.addWidget(QLabel(f"<b>Uploaded Supporting Documents ({len(uploaded)}):</b>"))
        if uploaded:
            for doc in uploaded:
                row_f = QFrame()
                row_f.setObjectName("Card")
                rl = QHBoxLayout(row_f)
                rl.setContentsMargins(10, 6, 10, 6)
                rl.addWidget(QLabel(f"📄 {doc.get('name', 'Document')}"), 1)
                data_url = str(doc.get("data_url") or "")
                if data_url:
                    view_b = QPushButton("🔍 View")
                    view_b.setObjectName("SecondaryBtn")
                    view_b.clicked.connect(lambda _=False, src=data_url, nm=doc.get("name", "Doc"): self._view_doc(src, nm))
                    rl.addWidget(view_b)
                cb = QComboBox()
                cb.addItems(["Verified", "Pending", "Rejected"])
                cb.setCurrentText(doc.get("status") or "Pending")
                rl.addWidget(cb)
                self._doc_combos.append((doc, cb))
                root.addWidget(row_f)
        else:
            no_doc = QLabel("No digital attachments uploaded — verify physical documents at counter.")
            no_doc.setStyleSheet("color:#64748B; font-size:12px;")
            root.addWidget(no_doc)

        role_row = QHBoxLayout()
        role_row.addWidget(QLabel("<b>Signing Authority:</b>"))
        self.authority_combo = QComboBox()
        self.authority_combo.addItems(["Gram Sevak & Sarpanch", "Sarpanch", "Gram Sevak", "Talathi"])
        role_row.addWidget(self.authority_combo, 1)
        root.addLayout(role_row)

        root.addWidget(QLabel("<b>Official Digital Signature (Draw below or leave blank for Digital QR Seal):</b>"))
        self.sig_pad = SignaturePadWidget(500, 105, self)
        root.addWidget(self.sig_pad)
        clr = QPushButton("Clear Signature")
        clr.setObjectName("SecondaryBtn")
        clr.clicked.connect(self.sig_pad.clear)
        root.addWidget(clr, alignment=Qt.AlignmentFlag.AlignLeft)

        self.remarks_in = QTextEdit(cert.get("remarks") or "")
        self.remarks_in.setPlaceholderText("Official verification remarks...")
        self.remarks_in.setFixedHeight(54)
        root.addWidget(self.remarks_in)

        btns = QHBoxLayout()
        btns.addStretch(1)
        rej = QPushButton("❌ Reject")
        rej.setObjectName("SecondaryBtn")
        rej.clicked.connect(self._reject)
        iss = QPushButton("✅ Verify Docs, Sign && Issue Certificate PDF")
        iss.setObjectName("PrimaryBtn")
        iss.clicked.connect(self._approve)
        btns.addWidget(rej)
        btns.addWidget(iss)
        root.addLayout(btns)

    def _view_doc(self, src: str, name: str) -> None:
        if pixmap_from_src(src):
            PhotoLightbox(src, f"Supporting Document — {name}", self).exec()
            return
        if "," in src:
            dest, _ = QFileDialog.getSaveFileName(self, "Save Document to View", name)
            if dest:
                Path(dest).write_bytes(base64.b64decode(src.split(",", 1)[1]))

    def _approve(self) -> None:
        for _doc, cb in self._doc_combos:
            if cb.currentText() == "Pending":
                cb.setCurrentText("Verified")
        self.decision = "Approved"
        self.accept()

    def _reject(self) -> None:
        if not self.remarks_in.toPlainText().strip():
            self.remarks_in.setPlainText("Supporting documents incomplete or rejected on verification.")
        self.decision = "Rejected"
        self.accept()

    def updated_docs(self) -> list[dict[str, Any]]:
        return [{**doc, "status": cb.currentText()} for doc, cb in self._doc_combos]


class CertificatesView(QWidget):
    def __init__(
        self,
        repo: ScaffoldRepositories,
        sms_service: SMSService,
        notify_cb: Callable[[str, str], None],
        on_data_changed: Callable[[], None],
        pdf_service: PDFReportService | None = None,
        session: UserSession | None = None,
        translator: Translator | None = None,
    ) -> None:
        super().__init__()
        self.repo = repo
        self.sms_service = sms_service
        self.notify_cb = notify_cb
        self.on_data_changed = on_data_changed
        self.pdf_service = pdf_service or PDFReportService()
        self.session = session
        self.translator = translator
        self._status_filter = "All"

        root = make_page_scroll(self)
        hdr_lay, _ = _crumb_and_header(
            "🏠 Dashboard  ›  Certificate Applications",
            "Certificate Management & Digital Issuance",
            "Verify villager uploaded documents, apply Sarpanch / Gram Sevak e-sign, and issue official PDF certificates",
            "+ New Application",
            self._new_app,
            translator=translator,
            keys=("certificates_crumb", "certificates_title", "certificates_subtitle", "certificates_add"),
        )
        root.addLayout(hdr_lay)

        kpi_row = QHBoxLayout()
        self.kpi_all = KpiCard("Total Applications", "0", "", "#475569", "certificates", "#F8FAFC")
        self.kpi_pend = KpiCard("Pending", "0", "", "#D97706", "certificates", "#FFFBEB")
        self.kpi_app = KpiCard("Approved", "0", "", "#16A34A", "certificates", "#F0FDF4")
        self.kpi_rej = KpiCard("Rejected", "0", "", "#DC2626", "certificates", "#FFF5F5")
        for c in (self.kpi_all, self.kpi_pend, self.kpi_app, self.kpi_rej):
            kpi_row.addWidget(c, 1)
        root.addLayout(kpi_row)

        bar = QHBoxLayout()
        self.tabs = QTabBar()
        for t in ("All", "Pending", "Under Review", "Approved", "Rejected"):
            self.tabs.addTab(t)
        self.tabs.currentChanged.connect(self._on_tab)
        self.search_in = QLineEdit()
        self.search_in.setPlaceholderText("Search application ID, applicant, certificate type...")
        self.search_in.setMaximumWidth(320)
        self.search_in.textChanged.connect(self.refresh)
        bar.addWidget(self.tabs)
        bar.addStretch(1)
        bar.addWidget(self.search_in)
        root.addLayout(bar)

        self.table = QTableWidget(0, 7)
        self.table.setMinimumHeight(400)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels([
            "Application ID", "Applicant", "Certificate Type", "Docs & Proofs", "Applied Date", "Status", "Actions"
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 124)
        self.table.setColumnWidth(1, 180)
        self.table.setColumnWidth(2, 175)
        self.table.setColumnWidth(4, 105)
        self.table.setColumnWidth(5, 124)
        self.table.setColumnWidth(6, 200)
        root.addWidget(self.table)
        self.refresh()

    def _on_tab(self, idx: int) -> None:
        self._status_filter = ("All", "Pending", "Under Review", "Approved", "Rejected")[idx]
        self.refresh()

    def refresh(self) -> None:
        all_rows = self.repo.list_certificates()
        self.kpi_all.update_data("Total Applications", str(len(all_rows)), "All records")
        self.kpi_pend.update_data("Pending", str(sum(1 for r in all_rows if r["status"] in ("Pending", "Under Review"))), "Needs review")
        self.kpi_app.update_data("Approved", str(sum(1 for r in all_rows if r["status"] == "Approved")), "Issued")
        self.kpi_rej.update_data("Rejected", str(sum(1 for r in all_rows if r["status"] == "Rejected")), "Closed")

        rows = self.repo.list_certificates(self.search_in.text(), self._status_filter)
        reset_table(self.table)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setRowHeight(i, 58)
            self.table.setItem(i, 0, QTableWidgetItem(r["application_no"]))
            app_lbl = QLabel(f"<b>{r['applicant_name']}</b> (W{r.get('ward', '-')})<br><span style='color:#64748B;font-size:11px;'>{r['applicant_phone']}</span>")
            app_lbl.setContentsMargins(4, 2, 4, 2)
            self.table.setCellWidget(i, 1, app_lbl)
            self.table.setItem(i, 2, QTableWidgetItem(r["certificate_type"]))
            uploaded = r.get("uploaded_docs") or []
            doc_summary = ", ".join(r["docs"])
            if uploaded:
                doc_summary = f"[{len(uploaded)} uploaded file(s)] {doc_summary}"
            self.table.setItem(i, 3, QTableWidgetItem(doc_summary))
            self.table.setItem(i, 4, QTableWidgetItem(r["applied_at"][:10]))
            self.table.setCellWidget(i, 5, badge_cell(r["status"]))

            wrap = QWidget()
            wl = QHBoxLayout(wrap)
            wl.setContentsMargins(4, 4, 4, 4)
            wl.setSpacing(6)
            verify_btn = QPushButton("📄 Inspect && Issue" if r["status"] != "Approved" else "✅ Issued / Re-Sign")
            verify_btn.setObjectName("PrimaryBtn" if r["status"] != "Approved" else "SecondaryBtn")
            verify_btn.clicked.connect(lambda _=False, row=r: self._open_verify_dialog(row))
            wl.addWidget(verify_btn)
            self.table.setCellWidget(i, 6, wrap)

    def _new_app(self) -> None:
        dlg = NewCertificateDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            created = self.repo.create_certificate(dlg.get_data())
            self.refresh()
            self.on_data_changed()
            self.notify_cb(f"Certificate application {created['application_no']} registered.", "success")

    def _open_verify_dialog(self, cert_row: dict[str, Any]) -> None:
        dlg = CertificateVerifyDialog(cert_row, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        remarks = dlg.remarks_in.toPlainText().strip()
        signer_name = self.session.full_name if self.session else "Grampanchayat Official"
        if dlg.decision == "Approved":
            village = self.repo.get_village_profile()
            portal_url = self.repo.get_config("portal_base_url", "http://localhost:5173") or "http://localhost:5173"
            cert_for_pdf = {**cert_row, "uploaded_docs": dlg.updated_docs(), "remarks": remarks}
            _, pdf_b64, sig_hash = self.pdf_service.generate_official_certificate_pdf(
                village=village,
                cert_app=cert_for_pdf,
                signed_by=signer_name,
                signer_role=dlg.authority_combo.currentText(),
                signature_b64=dlg.sig_pad.to_data_url(),
                portal_base_url=portal_url,
            )
            row = self.repo.verify_and_issue_certificate(
                cert_row["id"],
                status="Approved",
                uploaded_docs=dlg.updated_docs(),
                remarks=remarks or "Verified & digitally signed certificate issued",
                verified_by=signer_name,
                issued_pdf_data_url=pdf_b64,
                issued_qr_token=sig_hash,
            )
        else:
            row = self.repo.verify_and_issue_certificate(
                cert_row["id"],
                status="Rejected",
                uploaded_docs=dlg.updated_docs(),
                remarks=remarks,
                verified_by=signer_name,
            )
        if row:
            sms_res = self.sms_service.notify_certificate_updated(
                row["applicant_phone"], row["application_no"], row["certificate_type"], row["status"], row["id"]
            )
            self.refresh()
            self.on_data_changed()
            if sms_res.success:
                self.notify_cb(f"{row['application_no']} marked {row['status']} & SMS sent ({sms_res.adapter_name}).", "success")
            else:
                self.notify_cb(f"{row['application_no']} marked {row['status']}, but SMS failed ({sms_res.adapter_name}): {sms_res.detail}", "warning")

    def _set_status(self, cert_id: str, status: str) -> None:
        row = self.repo.update_certificate_status(cert_id, status)
        if row:
            sms_res = self.sms_service.notify_certificate_updated(
                row["applicant_phone"], row["application_no"], row["certificate_type"], status, cert_id
            )
            self.refresh()
            self.on_data_changed()
            if sms_res.success:
                self.notify_cb(f"{row['application_no']} marked {status} & SMS sent ({sms_res.adapter_name}).", "success")
            else:
                self.notify_cb(f"{row['application_no']} marked {status}, but SMS failed ({sms_res.adapter_name}): {sms_res.detail}", "warning")


# ============================================================================
# 2. FINANCIAL MANAGEMENT
# ============================================================================
class NewFinanceTxDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Record Income / Expense Entry")
        self.setMinimumWidth(430)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.tx_type = QComboBox()
        self.tx_type.addItem("Income (Funds Received)", "income")
        self.tx_type.addItem("Expense (Voucher Payment)", "expense")
        self.cat = QComboBox()
        self.cat.addItems([
            "15th Finance Commission", "State Grant & Local Tax",
            "Road & Infrastructure", "Water Supply", "Sanitation", "Education", "Health", "Others",
        ])
        self.title = QLineEdit()
        self.amount = QDoubleSpinBox()
        self.amount.setRange(100, 100000000)
        self.amount.setValue(50000)
        self.amount.setSingleStep(10000)
        self.ref = QLineEdit()
        self.ref.setPlaceholderText("e.g. VOUCH-125")

        form.addRow("Type:", self.tx_type)
        form.addRow("Category:", self.cat)
        form.addRow("Description *:", self.title)
        form.addRow("Amount (₹):", self.amount)
        form.addRow("Reference / Voucher:", self.ref)
        root.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch(1)
        c = QPushButton("Cancel")
        c.setObjectName("SecondaryBtn")
        c.clicked.connect(self.reject)
        s = QPushButton("Save Entry")
        s.setObjectName("PrimaryBtn")
        s.clicked.connect(self._save)
        btns.addWidget(c)
        btns.addWidget(s)
        root.addLayout(btns)

    def _save(self) -> None:
        if not self.title.text().strip():
            QMessageBox.warning(self, "Required", "Description is required.")
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "tx_type": self.tx_type.currentData(),
            "category": self.cat.currentText(),
            "title": self.title.text().strip(),
            "amount": self.amount.value(),
            "tx_date": datetime.now().strftime("%Y-%m-%d"),
            "reference_no": self.ref.text().strip() or f"TX-{datetime.now().strftime('%H%M%S')}",
        }


class NewTaxAssessmentDialog(QDialog):
    """Modal to add a property/water tax assessment row (Namuna 9)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add House & Water Tax Assessment")
        self.setMinimumWidth(420)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.prop_no = QLineEdit()
        self.prop_no.setPlaceholderText("e.g. GP-H-106")
        self.owner = QLineEdit()
        self.phone = QLineEdit("+91")
        self.ward = QSpinBox()
        self.ward.setRange(1, 10)
        self.house_tax = QDoubleSpinBox()
        self.house_tax.setRange(0, 100000)
        self.house_tax.setValue(450)
        self.water_tax = QDoubleSpinBox()
        self.water_tax.setRange(0, 100000)
        self.water_tax.setValue(300)
        self.fy = QLineEdit("2026-27")
        form.addRow("Property No *:", self.prop_no)
        form.addRow("Owner Name *:", self.owner)
        form.addRow("Phone:", self.phone)
        form.addRow("Ward:", self.ward)
        form.addRow("House Tax (₹):", self.house_tax)
        form.addRow("Water Tax (₹):", self.water_tax)
        form.addRow("Financial Year:", self.fy)
        root.addLayout(form)
        btns = QHBoxLayout()
        btns.addStretch(1)
        ok = QPushButton("Save Assessment")
        ok.setObjectName("PrimaryBtn")
        ok.clicked.connect(self._save)
        btns.addWidget(ok)
        root.addLayout(btns)

    def _save(self) -> None:
        if not self.prop_no.text().strip() or not self.owner.text().strip():
            QMessageBox.warning(self, "Required", "Property No and Owner Name are required.")
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "property_no": self.prop_no.text().strip(),
            "owner_name": self.owner.text().strip(),
            "owner_phone": self.phone.text().strip(),
            "ward": self.ward.value(),
            "house_tax": self.house_tax.value(),
            "water_tax": self.water_tax.value(),
            "financial_year": self.fy.text().strip() or "2026-27",
        }


class FinanceView(QWidget):
    def __init__(
        self,
        repo: ScaffoldRepositories,
        notify_cb: Callable[[str, str], None],
        on_data_changed: Callable[[], None],
        pdf_service: PDFReportService | None = None,
        translator: Translator | None = None,
    ) -> None:
        super().__init__()
        self.repo = repo
        self.notify_cb = notify_cb
        self.on_data_changed = on_data_changed
        self.pdf_service = pdf_service or PDFReportService()

        root = make_page_scroll(self)
        hdr_lay, _ = _crumb_and_header(
            "🏠 Dashboard  ›  Financial Management",
            "Financial Overview & Transparency Ledger",
            "Track funds, expenses, House/Water tax assessments (Namuna 9/10) & UPI collection",
            "+ Add Transaction",
            self._add_tx,
            translator=translator,
            keys=("finance_crumb", "finance_title", "finance_subtitle", "finance_add"),
        )
        root.addLayout(hdr_lay)

        kpi_row = QHBoxLayout()
        self.kpi_rec = KpiCard("Total Funds Received", "₹0", "", "#16A34A", "finance", "#F0FDF4")
        self.kpi_exp = KpiCard("Total Expenses", "₹0", "", "#DC2626", "finance", "#FFF5F5")
        self.kpi_bal = KpiCard("Available Balance", "₹0", "", "#2563EB", "finance", "#F0F9FF")
        self.kpi_tax = KpiCard("Tax Dues / Pending", "₹0", "", "#D97706", "finance", "#FFFBEB")
        for c in (self.kpi_rec, self.kpi_exp, self.kpi_bal, self.kpi_tax):
            kpi_row.addWidget(c, 1)
        root.addLayout(kpi_row)

        self.tabs = QTabWidget()
        self.tabs.tabBar().setExpanding(False)

        # Tab 1: Budget & Transparency Ledger
        ledger_tab = QWidget()
        ledger_lay = QVBoxLayout(ledger_tab)
        ledger_lay.setContentsMargins(6, 10, 6, 6)
        ledger_lay.setSpacing(10)

        charts_row = QHBoxLayout()
        charts_row.setSpacing(12)
        c1 = QFrame()
        c1.setObjectName("Card")
        c1_l = QVBoxLayout(c1)
        c1_l.addWidget(QLabel("<b>Fund Utilisation Trend</b>"))
        self.trend_chart = FinanceTrendChartWidget(185)
        c1_l.addWidget(self.trend_chart)

        c2 = QFrame()
        c2.setObjectName("Card")
        c2_l = QVBoxLayout(c2)
        c2_l.addWidget(QLabel("<b>Category-wise Expenses</b>"))
        self.cat_donut = CategoryExpenseDonutWidget(185)
        c2_l.addWidget(self.cat_donut)
        charts_row.addWidget(c1, 1)
        charts_row.addWidget(c2, 1)
        ledger_lay.addLayout(charts_row)

        f_row = QHBoxLayout()
        self.type_combo = QComboBox()
        self.type_combo.addItems(["All", "Income", "Expense"])
        self.type_combo.currentTextChanged.connect(self.refresh)
        f_row.addWidget(QLabel("Filter Type:"))
        f_row.addWidget(self.type_combo)
        f_row.addStretch(1)
        ledger_lay.addLayout(f_row)

        self.table = QTableWidget(0, 6)
        self.table.setMinimumHeight(320)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels(["Date", "Type", "Category", "Description", "Reference", "Amount"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 108)
        self.table.setColumnWidth(1, 108)
        self.table.setColumnWidth(2, 145)
        self.table.setColumnWidth(4, 140)
        self.table.setColumnWidth(5, 125)
        ledger_lay.addWidget(self.table)
        self.tabs.addTab(ledger_tab, "📊 Budget && Ledger")

        # Tab 2: House & Water Tax (Namuna 9/10 + UPI Verification)
        tax_tab = QWidget()
        tax_lay = QVBoxLayout(tax_tab)
        tax_lay.setContentsMargins(6, 10, 6, 6)
        tax_lay.setSpacing(10)

        t_bar = QHBoxLayout()
        self.tax_search = QLineEdit()
        self.tax_search.setPlaceholderText("Search Property No (GP-H-101) or Owner Name...")
        self.tax_search.textChanged.connect(self.refresh)
        self.tax_status = QComboBox()
        self.tax_status.addItems(["All", "Unpaid", "Verification Pending", "Paid"])
        self.tax_status.currentTextChanged.connect(self.refresh)
        add_tax_btn = QPushButton("+ Add Property Tax")
        add_tax_btn.setObjectName("PrimaryBtn")
        add_tax_btn.clicked.connect(self._add_tax_assessment)
        t_bar.addWidget(self.tax_search, 2)
        t_bar.addWidget(self.tax_status, 1)
        t_bar.addWidget(add_tax_btn)
        tax_lay.addLayout(t_bar)

        self.tax_table = QTableWidget(0, 7)
        self.tax_table.setMinimumHeight(380)
        self.tax_table.setShowGrid(False)
        self.tax_table.setAlternatingRowColors(True)
        self.tax_table.setHorizontalHeaderLabels(["Property No", "Owner", "Ward", "House + Water", "UTR / Receipt", "Status", "Action"])
        self.tax_table.verticalHeader().setVisible(False)
        self.tax_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tax_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tax_table.setColumnWidth(0, 110)
        self.tax_table.setColumnWidth(2, 70)
        self.tax_table.setColumnWidth(3, 145)
        self.tax_table.setColumnWidth(4, 170)
        self.tax_table.setColumnWidth(5, 155)
        self.tax_table.setColumnWidth(6, 195)
        tax_lay.addWidget(self.tax_table)
        self.tabs.addTab(tax_tab, "🏠 House && Water Tax (UPI)")

        root.addWidget(self.tabs)
        self.refresh()

    def refresh(self) -> None:
        all_rows = self.repo.list_finance()
        rec = sum(float(r["amount"]) for r in all_rows if r["tx_type"] == "income")
        exp = sum(float(r["amount"]) for r in all_rows if r["tx_type"] == "expense")
        self.kpi_rec.update_data("Total Funds Received", f"₹{rec/100000:.2f} L", "FY 2026-27")
        self.kpi_exp.update_data("Total Expenses", f"₹{exp/100000:.2f} L", "Audited vouchers")
        self.kpi_bal.update_data("Available Balance", f"₹{(rec-exp)/100000:.2f} L", "Publicly visible")

        all_tax = self.repo.list_tax_assessments()
        unpaid_total = sum(float(t["house_tax"]) + float(t["water_tax"]) for t in all_tax if t["status"] != "Paid")
        pending_cnt = sum(1 for t in all_tax if t["status"] == "Verification Pending")
        self.kpi_tax.update_data("Tax Dues / Pending", f"₹{unpaid_total:,.0f}", f"{pending_cnt} UPI claim(s) to verify")

        self.trend_chart.plot(all_rows)
        self.cat_donut.plot(all_rows)

        rows = self.repo.list_finance(tx_type=self.type_combo.currentText())
        reset_table(self.table)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setRowHeight(i, 48)
            self.table.setItem(i, 0, QTableWidgetItem(r["tx_date"]))
            lbl = "Income" if r["tx_type"] == "income" else "Expense"
            self.table.setCellWidget(i, 1, badge_cell(lbl))
            self.table.setItem(i, 2, QTableWidgetItem(r["category"]))
            self.table.setItem(i, 3, QTableWidgetItem(r["title"]))
            self.table.setItem(i, 4, QTableWidgetItem(r["reference_no"]))
            self.table.setItem(i, 5, QTableWidgetItem(f"₹{float(r['amount']):,.0f}"))

        t_rows = self.repo.list_tax_assessments(
            search=self.tax_search.text().strip(),
            status=self.tax_status.currentText(),
        )
        reset_table(self.tax_table)
        self.tax_table.setRowCount(len(t_rows))
        for i, t in enumerate(t_rows):
            self.tax_table.setRowHeight(i, 50)
            total_due = float(t["house_tax"]) + float(t["water_tax"])
            self.tax_table.setItem(i, 0, QTableWidgetItem(t["property_no"]))
            self.tax_table.setItem(i, 1, QTableWidgetItem(f"{t['owner_name']}\n{t.get('owner_phone', '')}"))
            self.tax_table.setItem(i, 2, QTableWidgetItem(f"Ward {t['ward']}"))
            self.tax_table.setItem(i, 3, QTableWidgetItem(f"₹{total_due:,.0f}\n(H:₹{t['house_tax']:.0f} W:₹{t['water_tax']:.0f})"))
            ref_txt = t.get("receipt_no") or t.get("utr_ref") or "—"
            self.tax_table.setItem(i, 4, QTableWidgetItem(ref_txt))
            st_map = {
                "Paid": "Approved",
                "Verification Pending": "In Progress",
                "Unpaid": "Pending",
            }
            self.tax_table.setCellWidget(i, 5, badge_cell(t["status"], st_map.get(t["status"], t["status"])))
            act_btn = QPushButton()
            act_btn.setMinimumHeight(34)
            if t["status"] == "Verification Pending":
                act_btn.setText("Verify && Receipt")
                act_btn.setObjectName("PrimaryBtn")
                act_btn.clicked.connect(lambda _=False, row=t: self._verify_and_issue_tax(row))
            elif t["status"] == "Unpaid":
                act_btn.setText("Collect && Receipt")
                act_btn.setObjectName("SecondaryBtn")
                act_btn.clicked.connect(lambda _=False, row=t: self._collect_and_issue_tax(row))
            else:
                act_btn.setText("Open Receipt")
                act_btn.setObjectName("SecondaryBtn")
                act_btn.clicked.connect(lambda _=False, row=t: self._open_tax_receipt(row))
            self.tax_table.setCellWidget(i, 6, act_btn)

    def _add_tx(self) -> None:
        dlg = NewFinanceTxDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.repo.create_finance_tx(dlg.get_data())
            self.refresh()
            self.on_data_changed()
            self.notify_cb("Financial transaction recorded & synced.", "success")

    def _add_tax_assessment(self) -> None:
        dlg = NewTaxAssessmentDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.repo.create_tax_assessment(dlg.get_data())
            self.refresh()
            self.on_data_changed()
            self.notify_cb("Property & Water tax assessment added.", "success")

    def _issue_tax_receipt_pdf(self, row: dict[str, Any], receipt_no: str) -> tuple[Path, str]:
        village = self.repo.get_village_profile()
        portal_url = self.repo.get_config("portal_base_url", "http://localhost:5173") or "http://localhost:5173"
        updated_row = {**row, "receipt_no": receipt_no}
        out_path, _, _ = self.pdf_service.generate_tax_receipt_pdf(
            village=village,
            tax_row=updated_row,
            issued_by="Gram Sevak / Clerk",
            portal_base_url=portal_url,
        )
        data_url = f"data:application/pdf;base64,{base64.b64encode(out_path.read_bytes()).decode('ascii')}"
        return out_path, data_url

    def _verify_and_issue_tax(self, row: dict[str, Any]) -> None:
        receipt_no = f"TAX2026-{datetime.now().strftime('%m%d%H%M')}"
        out_path, data_url = self._issue_tax_receipt_pdf(row, receipt_no)
        self.repo.verify_and_issue_tax_receipt(row["id"], approved=True, receipt_no=receipt_no, receipt_pdf_data_url=data_url)
        self.refresh()
        self.on_data_changed()
        self.notify_cb(f"Tax Receipt {receipt_no} verified & issued ({out_path.name}).", "success")

    def _collect_and_issue_tax(self, row: dict[str, Any]) -> None:
        total_due = float(row["house_tax"]) + float(row["water_tax"])
        utr, ok = QInputDialog.getText(
            self,
            "Record Tax Payment",
            f"Collect ₹{total_due:,.0f} for {row['property_no']} ({row['owner_name']}).\nEnter Cash Receipt Ref / UPI UTR:",
            text=f"CASH-{datetime.now().strftime('%H%M%S')}",
        )
        if not ok or not utr.strip():
            return
        self.repo.submit_tax_payment_claim(row["id"], total_due, utr.strip())
        refreshed = next((r for r in self.repo.list_tax_assessments() if r["id"] == row["id"]), row)
        self._verify_and_issue_tax(refreshed)

    def _open_tax_receipt(self, row: dict[str, Any]) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        receipt_no = row.get("receipt_no") or f"TAX2026-{row['property_no']}"
        out_path, _ = self._issue_tax_receipt_pdf(row, receipt_no)
        try:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(out_path)))
        except Exception:
            pass
        self.notify_cb(f"Tax Receipt ready: {out_path}", "info")


# ============================================================================
# 3. WASTE MANAGEMENT
# ============================================================================
class NewWasteRouteDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add Waste Collection Route")
        self.setMinimumWidth(400)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.ward = QSpinBox()
        self.ward.setRange(1, 10)
        self.area = QLineEdit()
        self.time = QLineEdit("8:00 AM - 10:00 AM")
        self.worker = QLineEdit()
        self.vehicle = QLineEdit("MH-14-GP-104")
        form.addRow("Ward:", self.ward)
        form.addRow("Area *:", self.area)
        form.addRow("Time Window:", self.time)
        form.addRow("Worker Name *:", self.worker)
        form.addRow("Vehicle No:", self.vehicle)
        root.addLayout(form)
        btns = QHBoxLayout()
        btns.addStretch(1)
        c = QPushButton("Cancel")
        c.setObjectName("SecondaryBtn")
        c.clicked.connect(self.reject)
        s = QPushButton("Add Schedule")
        s.setObjectName("PrimaryBtn")
        s.clicked.connect(self._save)
        btns.addWidget(c)
        btns.addWidget(s)
        root.addLayout(btns)

    def _save(self) -> None:
        if not self.area.text().strip() or not self.worker.text().strip():
            QMessageBox.warning(self, "Required", "Area and worker name are required.")
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "ward": self.ward.value(),
            "area_name": self.area.text().strip(),
            "collection_time": self.time.text().strip(),
            "assigned_worker": self.worker.text().strip(),
            "vehicle_number": self.vehicle.text().strip(),
        }


class WasteView(QWidget):
    def __init__(
        self,
        repo: ScaffoldRepositories,
        notify_cb: Callable[[str, str], None],
        translator: Translator | None = None,
    ) -> None:
        super().__init__()
        self.repo = repo
        self.notify_cb = notify_cb
        root = make_page_scroll(self)
        hdr_lay, _ = _crumb_and_header(
            "🏠 Dashboard  ›  Waste Management",
            "Waste Management",
            "Manage daily ward-wise collection routes, workers, and Ghanta Gadi vehicles",
            "+ Add Schedule",
            self._add_route,
            translator=translator,
            keys=("waste_crumb", "waste_title", "waste_subtitle", "waste_add"),
        )
        root.addLayout(hdr_lay)

        self.table = QTableWidget(0, 6)
        self.table.setMinimumHeight(380)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels(["Ward", "Area", "Collection Time", "Worker / Vehicle", "Status", "Action"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 86)
        self.table.setColumnWidth(2, 155)
        self.table.setColumnWidth(3, 185)
        self.table.setColumnWidth(4, 124)
        self.table.setColumnWidth(5, 138)
        root.addWidget(self.table)
        self.refresh()

    def refresh(self) -> None:
        rows = self.repo.list_waste_schedules()
        reset_table(self.table)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setRowHeight(i, 54)
            self.table.setItem(i, 0, QTableWidgetItem(f"Ward {r['ward']}"))
            self.table.setItem(i, 1, QTableWidgetItem(r["area_name"]))
            self.table.setItem(i, 2, QTableWidgetItem(r["collection_time"]))
            self.table.setItem(i, 3, QTableWidgetItem(f"{r['assigned_worker']} ({r['vehicle_number']})"))
            self.table.setCellWidget(i, 4, badge_cell(r["status"]))

            wrap = QWidget()
            wl = QHBoxLayout(wrap)
            wl.setContentsMargins(6, 4, 6, 4)
            next_st = "In Progress" if r["status"] == "Pending" else "Completed"
            btn = QPushButton("Start Route" if r["status"] == "Pending" else ("Complete" if r["status"] == "In Progress" else "Done ✓"))
            btn.setObjectName("PrimaryBtn" if r["status"] != "Completed" else "SecondaryBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setEnabled(r["status"] != "Completed")
            btn.clicked.connect(lambda _=False, wid=r["id"], w=r["ward"], st=next_st: self._advance(wid, w, st))
            wl.addWidget(btn)
            self.table.setCellWidget(i, 5, wrap)

    def _add_route(self) -> None:
        dlg = NewWasteRouteDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.repo.create_waste_schedule(dlg.get_data())
            self.refresh()
            self.notify_cb("Waste collection route added.", "success")

    def _advance(self, wid: str, ward: int, status: str) -> None:
        self.repo.toggle_waste_status(wid, status)
        self.refresh()
        self.notify_cb(f"Ward {ward} waste collection marked {status}.", "success")


# ============================================================================
# 4. GRAM SABHA & MEETINGS
# ============================================================================
class NewMeetingDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Schedule Gram Sabha / Committee Meeting")
        self.setMinimumWidth(460)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.title_en = QLineEdit()
        self.title_mr = QLineEdit()
        self.mtype = QComboBox()
        self.mtype.addItems(["Gram Sabha", "Committee"])
        self.date = QLineEdit(datetime.now().strftime("%Y-%m-%d 11:00"))
        self.venue = QLineEdit("Gram Panchayat Hall, Awasari Khurd")
        self.agenda = QTextEdit()
        self.agenda.setPlaceholderText("Comma-separated agenda items...")
        self.agenda.setFixedHeight(60)
        form.addRow("Title (EN) *:", self.title_en)
        form.addRow("Title (MR):", self.title_mr)
        form.addRow("Type:", self.mtype)
        form.addRow("Date & Time:", self.date)
        form.addRow("Venue:", self.venue)
        form.addRow("Agenda Items:", self.agenda)
        root.addLayout(form)
        btns = QHBoxLayout()
        btns.addStretch(1)
        c = QPushButton("Cancel")
        c.setObjectName("SecondaryBtn")
        c.clicked.connect(self.reject)
        s = QPushButton("Schedule Meeting")
        s.setObjectName("PrimaryBtn")
        s.clicked.connect(self._save)
        btns.addWidget(c)
        btns.addWidget(s)
        root.addLayout(btns)

    def _save(self) -> None:
        if not self.title_en.text().strip():
            QMessageBox.warning(self, "Required", "Meeting title is required.")
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "title_en": self.title_en.text().strip(),
            "title_mr": self.title_mr.text().strip() or self.title_en.text().strip(),
            "meeting_type": self.mtype.currentText(),
            "meeting_date": self.date.text().strip(),
            "venue": self.venue.text().strip(),
            "agenda": [x.strip() for x in self.agenda.toPlainText().split(",") if x.strip()],
        }


class CompleteSabhaDialog(QDialog):
    def __init__(self, meeting_title: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Record Attendance & Resolutions")
        self.setMinimumWidth(440)
        root = QVBoxLayout(self)
        root.addWidget(QLabel(f"<b>{meeting_title}</b>"))
        form = QFormLayout()
        self.att = QSpinBox()
        self.att.setRange(1, 2000)
        self.att.setValue(95)
        self.res = QTextEdit()
        self.res.setPlaceholderText("Summarize key decisions & resolutions passed...")
        self.res.setFixedHeight(80)
        form.addRow("Attendance Count:", self.att)
        form.addRow("Resolutions *:", self.res)
        root.addLayout(form)
        btns = QHBoxLayout()
        btns.addStretch(1)
        c = QPushButton("Cancel")
        c.setObjectName("SecondaryBtn")
        c.clicked.connect(self.reject)
        s = QPushButton("Publish Resolutions")
        s.setObjectName("PrimaryBtn")
        s.clicked.connect(self._save)
        btns.addWidget(c)
        btns.addWidget(s)
        root.addLayout(btns)

    def _save(self) -> None:
        if not self.res.toPlainText().strip():
            QMessageBox.warning(self, "Required", "Please enter resolutions summary.")
            return
        self.accept()


class GramSabhaView(QWidget):
    def __init__(
        self,
        repo: ScaffoldRepositories,
        notify_cb: Callable[[str, str], None],
        on_data_changed: Callable[[], None],
        translator: Translator | None = None,
    ) -> None:
        super().__init__()
        self.repo = repo
        self.notify_cb = notify_cb
        self.on_data_changed = on_data_changed
        self._filter_past: int | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 14)
        root.setSpacing(12)
        hdr_lay, _ = _crumb_and_header(
            "🏠 Dashboard  ›  Gram Sabha & Meetings",
            "Gram Sabha & Meetings",
            "Manage upcoming meetings, agendas, attendance, and published citizen resolutions",
            "+ Add Meeting",
            self._add_meeting,
            translator=translator,
            keys=("sabha_crumb", "sabha_title", "sabha_subtitle", "sabha_add"),
        )
        root.addLayout(hdr_lay)

        self.tabs = QTabBar()
        self.tabs.addTab("All Meetings")
        self.tabs.addTab("Upcoming")
        self.tabs.addTab("Past Meetings")
        self.tabs.currentChanged.connect(self._on_tab)
        root.addWidget(self.tabs)

        scroll = SmoothScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll_inner = QWidget()
        inner_lay = QVBoxLayout(scroll_inner)
        inner_lay.setContentsMargins(0, 0, 4, 0)
        self.cards_box = QVBoxLayout()
        self.cards_box.setSpacing(12)
        inner_lay.addLayout(self.cards_box)
        inner_lay.addStretch(1)
        scroll.setWidget(scroll_inner)
        root.addWidget(scroll, 1)
        self.refresh()

    def _on_tab(self, idx: int) -> None:
        self._filter_past = (None, 0, 1)[idx]
        self.refresh()

    def refresh(self) -> None:
        while self.cards_box.count():
            it = self.cards_box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for m in self.repo.list_gram_sabha(self._filter_past):
            card = QFrame()
            card.setObjectName("Card")
            lay = QVBoxLayout(card)
            lay.setContentsMargins(16, 14, 16, 14)
            top = QHBoxLayout()
            t = QLabel(f"<b>{m['title_en']}</b><br><span style='color:#64748B;'>{m['title_mr']}</span>")
            top.addWidget(t, 1)
            top.addWidget(badge_cell("Completed" if m["is_past"] else "Scheduled"))
            lay.addLayout(top)
            lay.addWidget(QLabel(f"📅 {m['meeting_date'][:16]}  |  📍 {m['venue']}  |  👥 Attendance: {m['attendance_count']}"))
            ag = QLabel(f"<b>Agenda:</b> {'  •  '.join(m['agenda'])}")
            ag.setWordWrap(True)
            lay.addWidget(ag)
            if m.get("resolutions_summary"):
                res = QLabel(f"<b>Resolutions:</b> {m['resolutions_summary']}")
                res.setWordWrap(True)
                res.setStyleSheet("color: #15803D;")
                lay.addWidget(res)
            elif not m["is_past"]:
                rec_btn = QPushButton("Record Attendance && Publish Resolutions")
                rec_btn.setObjectName("SecondaryBtn")
                rec_btn.clicked.connect(lambda _=False, row=m: self._complete_meeting(row))
                lay.addWidget(rec_btn, alignment=Qt.AlignmentFlag.AlignRight)
            self.cards_box.addWidget(card)

    def _add_meeting(self) -> None:
        dlg = NewMeetingDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.repo.create_gram_sabha(dlg.get_data())
            self.refresh()
            self.on_data_changed()
            self.notify_cb("Meeting scheduled & queued for sync.", "success")

    def _complete_meeting(self, row: dict[str, Any]) -> None:
        dlg = CompleteSabhaDialog(row["title_en"], self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.repo.complete_gram_sabha(row["id"], dlg.att.value(), dlg.res.toPlainText().strip())
            self.refresh()
            self.on_data_changed()
            self.notify_cb("Gram Sabha resolutions published.", "success")


# ============================================================================
# 5. MANAGE USERS & RBAC
# ============================================================================
class NewUserDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add Panchayat Official / Staff")
        self.setMinimumWidth(410)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit()
        self.phone = QLineEdit()
        self.role = QComboBox()
        self.role.addItems(["staff", "gram_sevak", "sarpanch", "admin"])
        self.dept = QComboBox()
        self.dept.addItems(["Administration", "Water Dept.", "Electricity Dept.", "Road Dept.", "Sanitation", "IT & Portal"])
        self.ward = QSpinBox()
        self.ward.setRange(1, 10)
        form.addRow("Full Name *:", self.name)
        form.addRow("Phone *:", self.phone)
        form.addRow("Role:", self.role)
        form.addRow("Department:", self.dept)
        form.addRow("Ward:", self.ward)
        root.addLayout(form)
        btns = QHBoxLayout()
        btns.addStretch(1)
        c = QPushButton("Cancel")
        c.setObjectName("SecondaryBtn")
        c.clicked.connect(self.reject)
        s = QPushButton("Create User")
        s.setObjectName("PrimaryBtn")
        s.clicked.connect(self._save)
        btns.addWidget(c)
        btns.addWidget(s)
        root.addLayout(btns)

    def _save(self) -> None:
        if not self.name.text().strip() or not self.phone.text().strip():
            QMessageBox.warning(self, "Required", "Name and phone are required.")
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "full_name": self.name.text().strip(),
            "phone": self.phone.text().strip(),
            "role": self.role.currentText(),
            "department": self.dept.currentText(),
            "ward": self.ward.value(),
        }


class UsersView(QWidget):
    def __init__(
        self,
        repo: ScaffoldRepositories,
        notify_cb: Callable[[str, str], None],
        translator: Translator | None = None,
    ) -> None:
        super().__init__()
        self.repo = repo
        self.notify_cb = notify_cb
        root = make_page_scroll(self)
        hdr_lay, _ = _crumb_and_header(
            "🏠 Dashboard  ›  Manage Users",
            "Citizen Verification & Users (RBAC)",
            "Approve or reject Villager Web registration requests (Voter ID & Photo) and manage Panchayat staff",
            "+ Add Official",
            self._add_user,
            translator=translator,
            keys=("users_crumb", "users_title", "users_subtitle", "users_add"),
        )
        root.addLayout(hdr_lay)

        self.tabs = QTabWidget()

        # Tab 1: Villager Web Registration Verification
        cit_tab = QWidget()
        cit_lay = QVBoxLayout(cit_tab)
        cit_lay.setContentsMargins(6, 8, 6, 6)
        self.cit_table = QTableWidget(0, 6)
        self.cit_table.setMinimumHeight(380)
        self.cit_table.setShowGrid(False)
        self.cit_table.setAlternatingRowColors(True)
        self.cit_table.setHorizontalHeaderLabels(["Photo", "Full Name", "Voter ID", "Ward / Phone", "Status", "Verify Action"])
        self.cit_table.verticalHeader().setVisible(False)
        self.cit_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.cit_table.setColumnWidth(0, 74)
        self.cit_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.cit_table.setColumnWidth(2, 130)
        self.cit_table.setColumnWidth(3, 145)
        self.cit_table.setColumnWidth(4, 115)
        self.cit_table.setColumnWidth(5, 190)
        cit_lay.addWidget(self.cit_table, 1)
        self.tabs.addTab(cit_tab, "Citizen Registrations")

        # Tab 2: Panchayat Officials (RBAC)
        staff_tab = QWidget()
        staff_lay = QVBoxLayout(staff_tab)
        staff_lay.setContentsMargins(6, 8, 6, 6)
        self.table = QTableWidget(0, 7)
        self.table.setMinimumHeight(380)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels(["Full Name", "Role", "Department", "Ward", "Phone", "Status", "Action"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 145)
        self.table.setColumnWidth(5, 105)
        self.table.setColumnWidth(6, 126)
        staff_lay.addWidget(self.table, 1)
        self.tabs.addTab(staff_tab, "Panchayat Officials")

        root.addWidget(self.tabs, 1)
        self.refresh()

    def refresh(self) -> None:
        self._refresh_citizens()
        rows = self.repo.list_users()
        reset_table(self.table)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setRowHeight(i, 54)
            self.table.setItem(i, 0, QTableWidgetItem(r["full_name"]))

            role_wrap = QWidget()
            rl = QHBoxLayout(role_wrap)
            rl.setContentsMargins(4, 6, 4, 6)
            rc = QComboBox()
            for code, label in [("staff", "Staff"), ("gram_sevak", "Gram Sevak"), ("sarpanch", "Sarpanch"), ("admin", "Admin")]:
                rc.addItem(label, code)
            idx = rc.findData(r["role"])
            if idx >= 0:
                rc.setCurrentIndex(idx)
            rc.currentIndexChanged.connect(lambda _idx, uid=r["id"], box=rc: self._change_role(uid, box.currentData()))
            rl.addWidget(rc)
            self.table.setCellWidget(i, 1, role_wrap)

            self.table.setItem(i, 2, QTableWidgetItem(r.get("department") or "-"))
            self.table.setItem(i, 3, QTableWidgetItem(f"Ward {r['ward']}" if r.get("ward") else "-"))
            self.table.setItem(i, 4, QTableWidgetItem(r.get("phone") or "-"))
            self.table.setCellWidget(i, 5, badge_cell("Active" if r["is_active"] else "Inactive"))

            wrap = QWidget()
            wl = QHBoxLayout(wrap)
            wl.setContentsMargins(4, 4, 4, 4)
            btn = QPushButton("Disable" if r["is_active"] else "Enable")
            btn.setObjectName("SecondaryBtn")
            btn.clicked.connect(lambda _=False, uid=r["id"]: self._toggle(uid))
            wl.addWidget(btn)
            self.table.setCellWidget(i, 6, wrap)

    def _refresh_citizens(self) -> None:
        citizens = self.repo.list_citizen_accounts()
        pending_cnt = sum(1 for c in citizens if c["approval_status"] == "Pending")
        self.tabs.setTabText(0, f"Citizen Registrations ({pending_cnt} Pending)" if pending_cnt else "Citizen Registrations")
        reset_table(self.cit_table)
        self.cit_table.setRowCount(len(citizens))
        for i, c in enumerate(citizens):
            self.cit_table.setRowHeight(i, 60)

            photo_wrap = QWidget()
            pl = QHBoxLayout(photo_wrap)
            pl.setContentsMargins(4, 4, 4, 4)
            photo_src = c.get("photo_data_url") or ""
            pix = pixmap_from_src(photo_src)
            if pix:
                pbtn = QPushButton()
                pbtn.setFixedSize(48, 48)
                pbtn.setStyleSheet("padding:0; border:1px solid #CBD5E1; border-radius:6px; background:#F8FAFC;")
                pbtn.setToolTip("Click to inspect citizen photo")
                pbtn.setIcon(QIcon(pix.scaled(46, 46, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)))
                pbtn.setIconSize(pbtn.size())
                pbtn.clicked.connect(
                    lambda _=False, src=photo_src, nm=c["full_name"]: PhotoLightbox(src, f"Citizen Photo — {nm}", self).exec()
                )
                pl.addWidget(pbtn)
            else:
                lbl = QLabel("No Photo")
                lbl.setStyleSheet("color:#64748B; font-size:11px;")
                pl.addWidget(lbl)
            self.cit_table.setCellWidget(i, 0, photo_wrap)

            name_txt = c["full_name"]
            if c.get("rejection_reason"):
                name_txt += f"\nReason: {c['rejection_reason']}"
            self.cit_table.setItem(i, 1, QTableWidgetItem(name_txt))
            self.cit_table.setItem(i, 2, QTableWidgetItem(c["voter_id"]))
            self.cit_table.setItem(i, 3, QTableWidgetItem(f"Ward {c.get('ward', 1)} • {c.get('phone') or '-'}"))
            self.cit_table.setCellWidget(i, 4, badge_cell(c["approval_status"]))

            act_wrap = QWidget()
            al = QHBoxLayout(act_wrap)
            al.setContentsMargins(4, 4, 4, 4)
            al.setSpacing(6)
            acc_btn = QPushButton("Accept")
            acc_btn.setObjectName("PrimaryBtn")
            acc_btn.setEnabled(c["approval_status"] != "Approved")
            acc_btn.clicked.connect(lambda _=False, cid=c["id"]: self._review_citizen(cid, True))
            rej_btn = QPushButton("Reject")
            rej_btn.setObjectName("SecondaryBtn")
            rej_btn.setEnabled(c["approval_status"] != "Rejected")
            rej_btn.clicked.connect(lambda _=False, cid=c["id"]: self._review_citizen(cid, False))
            al.addWidget(acc_btn)
            al.addWidget(rej_btn)
            self.cit_table.setCellWidget(i, 5, act_wrap)

    def _review_citizen(self, citizen_id: str, approved: bool) -> None:
        reason = ""
        if not approved:
            text, ok = QInputDialog.getText(
                self,
                "Reject Citizen Registration",
                "Optional reason (shown to citizen):",
                text="Voter ID details did not match village records",
            )
            if not ok:
                return
            reason = text.strip()
        updated = self.repo.review_citizen_account(citizen_id, approved, reviewer_name="Admin", reason=reason)
        self.refresh()
        if updated:
            verb = "accepted" if approved else "rejected"
            self.notify_cb(f"Citizen '{updated['full_name']}' ({updated['voter_id']}) {verb}.", "success" if approved else "warning")

    def _add_user(self) -> None:
        dlg = NewUserDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            u = self.repo.create_user(dlg.get_data())
            self.refresh()
            self.notify_cb(f"Official '{u['full_name']}' added.", "success")

    def _toggle(self, uid: str) -> None:
        self.repo.toggle_user_active(uid)
        self.refresh()
        self.notify_cb("User status updated.", "info")

    def _change_role(self, uid: str, new_role: str) -> None:
        self.repo.update_user_role(uid, new_role)
        self.notify_cb(f"User role updated to {new_role.replace('_', ' ').title()}.", "success")
