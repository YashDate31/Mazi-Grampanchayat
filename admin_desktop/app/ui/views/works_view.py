"""Module 6: Works & Tenders (Track of Work) with Full Edit Modal & Photo Preview."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.db.repositories.work_repo import WorkRepository
from app.i18n.translator import Translator
from app.services.pdf_service import PDFReportService
from app.ui.components.kpi_card import KpiCard
from app.ui.components.photo_lightbox import PhotoLightbox, pixmap_from_src
from app.ui.components.smooth_scroll import make_page_scroll, reset_table
from app.ui.components.status_badge import badge_cell


class NewWorkDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.photo_path: str | None = None
        self.setWindowTitle("Add New Public Work / Tender")
        self.setMinimumWidth(480)
        root = QVBoxLayout(self)
        form = QFormLayout()

        self.title_en = QLineEdit()
        self.title_mr = QLineEdit()
        self.loc = QLineEdit()
        self.ward = QSpinBox()
        self.ward.setRange(1, 10)
        self.dept = QComboBox()
        self.dept.addItems(["Rural Development", "Water Supply", "Electricity Dept.", "Sanitation", "Education"])
        self.contractor = QLineEdit()
        self.cost = QDoubleSpinBox()
        self.cost.setRange(10000, 50000000)
        self.cost.setValue(500000)
        self.cost.setSingleStep(50000)
        self.status = QComboBox()
        self.status.addItems(["Tendering", "In Progress", "Completed", "Delayed"])
        self.status.setCurrentText("In Progress")
        self.progress = QSpinBox()
        self.progress.setRange(0, 100)
        self.progress.setValue(25)

        p_row = QHBoxLayout()
        self.p_lbl = QLabel("No site photo")
        self.p_lbl.setStyleSheet("color:#64748B;font-size:11px;")
        p_btn = QPushButton("Attach Photo")
        p_btn.setObjectName("SecondaryBtn")
        p_btn.clicked.connect(self._pick)
        p_row.addWidget(self.p_lbl, 1)
        p_row.addWidget(p_btn)

        form.addRow("Work Name (EN) *:", self.title_en)
        form.addRow("Work Name (MR):", self.title_mr)
        form.addRow("Location *:", self.loc)
        form.addRow("Ward:", self.ward)
        form.addRow("Department:", self.dept)
        form.addRow("Contractor:", self.contractor)
        form.addRow("Estimated Cost (₹):", self.cost)
        form.addRow("Status:", self.status)
        form.addRow("Progress (%):", self.progress)
        form.addRow("Site Photo:", p_row)
        root.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch(1)
        c = QPushButton("Cancel")
        c.setObjectName("SecondaryBtn")
        c.clicked.connect(self.reject)
        s = QPushButton("Save Work")
        s.setObjectName("PrimaryBtn")
        s.clicked.connect(self._save)
        btns.addWidget(c)
        btns.addWidget(s)
        root.addLayout(btns)

    def _pick(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Site Photo", "", "Images (*.png *.jpg *.jpeg)")
        if path:
            self.photo_path = path
            self.p_lbl.setText(Path(path).name)

    def _save(self) -> None:
        if not self.title_en.text().strip() or not self.loc.text().strip():
            QMessageBox.warning(self, "Required", "Work name and location are required.")
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        today = datetime.now().strftime("%Y-%m-%d")
        end = (datetime.now() + timedelta(days=90)).strftime("%Y-%m-%d")
        return {
            "title_en": self.title_en.text().strip(),
            "title_mr": self.title_mr.text().strip() or self.title_en.text().strip(),
            "location_text": self.loc.text().strip(),
            "ward": self.ward.value(),
            "department": self.dept.currentText(),
            "contractor_name": self.contractor.text().strip(),
            "estimated_cost": self.cost.value(),
            "start_date": today,
            "expected_end_date": end,
            "progress_percent": self.progress.value(),
            "status": self.status.currentText(),
            "photo_urls": [self.photo_path] if self.photo_path else [],
        }


class EditWorkDialog(QDialog):
    def __init__(self, row: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.photos = list(row.get("photo_urls") or [])
        self.setWindowTitle(f"Update Work — {row['work_code']}")
        self.setMinimumWidth(460)

        root = QVBoxLayout(self)
        root.addWidget(QLabel(f"<b>{row['title_en']}</b><br><span style='color:#64748B;'>Ward {row['ward']} • {row['location_text']}</span>"))
        form = QFormLayout()

        self.status_in = QComboBox()
        self.status_in.addItems(["Tendering", "In Progress", "Completed", "Delayed"])
        self.status_in.setCurrentText(row["status"])

        prog_row = QHBoxLayout()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(int(row["progress_percent"]))
        self.prog_lbl = QLabel(f"{row['progress_percent']}%")
        self.slider.valueChanged.connect(lambda v: self.prog_lbl.setText(f"{v}%"))
        prog_row.addWidget(self.slider, 1)
        prog_row.addWidget(self.prog_lbl)

        self.spent_in = QDoubleSpinBox()
        self.spent_in.setRange(0, 50000000)
        self.spent_in.setValue(float(row.get("amount_spent") or 0))
        self.spent_in.setSingleStep(25000)

        self.contractor_in = QLineEdit(row.get("contractor_name", ""))

        p_row = QHBoxLayout()
        self.p_lbl = QLabel(f"{len(self.photos)} photo(s) attached")
        p_btn = QPushButton("Attach Site Photo")
        p_btn.setObjectName("SecondaryBtn")
        p_btn.clicked.connect(self._pick_photo)
        p_row.addWidget(self.p_lbl, 1)
        p_row.addWidget(p_btn)

        form.addRow("Status:", self.status_in)
        form.addRow("Progress:", prog_row)
        form.addRow("Amount Spent (₹):", self.spent_in)
        form.addRow("Contractor:", self.contractor_in)
        form.addRow("Site Photo:", p_row)
        root.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch(1)
        c = QPushButton("Cancel")
        c.setObjectName("SecondaryBtn")
        c.clicked.connect(self.reject)
        s = QPushButton("Save Progress")
        s.setObjectName("PrimaryBtn")
        s.clicked.connect(self.accept)
        btns.addWidget(c)
        btns.addWidget(s)
        root.addLayout(btns)

    def _pick_photo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Site Photo", "", "Images (*.png *.jpg *.jpeg)")
        if path:
            self.photos.insert(0, path)
            self.p_lbl.setText(f"{len(self.photos)} photo(s) attached")

    def get_data(self) -> dict[str, Any]:
        prog = self.slider.value()
        st = self.status_in.currentText()
        if prog == 100 and st == "In Progress":
            st = "Completed"
        return {
            "progress_percent": prog,
            "status": st,
            "amount_spent": self.spent_in.value(),
            "contractor_name": self.contractor_in.text().strip(),
            "photo_urls": self.photos,
        }


class WorksView(QWidget):
    def __init__(
        self,
        repo: WorkRepository,
        translator: Translator,
        notify_cb: Callable[[str, str], None],
        on_data_changed: Callable[[], None],
    ) -> None:
        super().__init__()
        self.repo = repo
        self.translator = translator
        self.notify_cb = notify_cb
        self.on_data_changed = on_data_changed

        root = make_page_scroll(self)

        crumb = QLabel("🏠 Dashboard  ›  Works & Tenders  ›  Track of Work")
        crumb.setObjectName("Breadcrumb")
        root.addWidget(crumb)

        hdr = QHBoxLayout()
        col = QVBoxLayout()
        self.title_lbl = QLabel(self.translator.tr("works_title"))
        self.title_lbl.setObjectName("PageTitle")
        self.sub_lbl = QLabel(self.translator.tr("works_subtitle"))
        self.sub_lbl.setObjectName("PageSubtitle")
        col.addWidget(self.title_lbl)
        col.addWidget(self.sub_lbl)
        hdr.addLayout(col, 1)

        self.add_btn = QPushButton(self.translator.tr("add_new_work"))
        self.add_btn.setObjectName("PrimaryBtn")
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_work)
        hdr.addWidget(self.add_btn)
        root.addLayout(hdr)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self.kpi_total = KpiCard("Total Works", "0", "", "#2563EB", "works", "#F0F9FF")
        self.kpi_ongoing = KpiCard("Ongoing Works", "0", "", "#D97706", "works", "#FFFBEB")
        self.kpi_comp = KpiCard("Completed Works", "0", "", "#16A34A", "works", "#F0FDF4")
        self.kpi_delay = KpiCard("Delayed Works", "0", "", "#DC2626", "works", "#FFF5F5")
        self.kpi_cost = KpiCard("Total Estimated Cost", "₹0", "", "#7C3AED", "finance", "#F5F3FF")
        for c in (self.kpi_total, self.kpi_ongoing, self.kpi_comp, self.kpi_delay, self.kpi_cost):
            kpi_row.addWidget(c, 1)
        root.addLayout(kpi_row)

        f_card = QFrame()
        f_card.setObjectName("Card")
        f_lay = QHBoxLayout(f_card)
        f_lay.setContentsMargins(12, 10, 12, 10)
        f_lay.setSpacing(10)

        self.search_in = QLineEdit()
        self.search_in.setPlaceholderText("Search work name, code, location...")
        self.search_in.textChanged.connect(self.refresh)
        self.ward_combo = QComboBox()
        self.ward_combo.addItems(["All"] + [f"Ward {i}" for i in range(1, 7)])
        self.ward_combo.currentTextChanged.connect(self.refresh)
        self.status_combo = QComboBox()
        self.status_combo.addItems(["All", "In Progress", "Completed", "Delayed", "Tendering"])
        self.status_combo.currentTextChanged.connect(self.refresh)
        self.dept_combo = QComboBox()
        self.dept_combo.addItems(["All", "Rural Development", "Water Supply", "Electricity Dept.", "Sanitation"])
        self.dept_combo.currentTextChanged.connect(self.refresh)

        f_lay.addWidget(self.search_in, 2)
        f_lay.addWidget(self.ward_combo, 1)
        f_lay.addWidget(self.status_combo, 1)
        f_lay.addWidget(self.dept_combo, 1)
        root.addWidget(f_card)

        self.table = QTableWidget(0, 10)
        self.table.setMinimumHeight(400)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels([
            "Work Code", "Work Name", "Ward", "Department", "Estimated Cost",
            "Expected End", "Progress", "Status", "Photos", "Action",
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 115)
        self.table.setColumnWidth(2, 76)
        self.table.setColumnWidth(3, 125)
        self.table.setColumnWidth(4, 118)
        self.table.setColumnWidth(5, 105)
        self.table.setColumnWidth(6, 115)
        self.table.setColumnWidth(7, 118)
        self.table.setColumnWidth(8, 72)
        self.table.setColumnWidth(9, 170)
        root.addWidget(self.table, 1)

        self.count_lbl = QLabel("Showing 0 works")
        self.count_lbl.setStyleSheet("font-size: 12px; color: #64748B;")
        root.addWidget(self.count_lbl)

        self.translator.language_changed.connect(self.retranslate)
        self.refresh()

    def refresh(self) -> None:
        s = self.repo.summary()
        self.kpi_total.update_data("Total Works", str(s["Total"]), "FY 2026-27")
        self.kpi_ongoing.update_data("Ongoing Works", str(s["In Progress"]), "Active")
        self.kpi_comp.update_data("Completed Works", str(s["Completed"]), "Delivered")
        self.kpi_delay.update_data("Delayed Works", str(s["Delayed"]), "Needs review")
        cr = s["total_cost"] / 10000000
        cost_txt = f"₹{cr:.2f} Cr" if cr >= 1 else f"₹{s['total_cost']/100000:.2f} L"
        self.kpi_cost.update_data("Total Estimated Cost", cost_txt, "Sanctioned budget")

        rows = self.repo.list_all(
            search=self.search_in.text(),
            ward=self.ward_combo.currentText(),
            status=self.status_combo.currentText(),
            department=self.dept_combo.currentText(),
        )
        self.count_lbl.setText(f"Showing {len(rows)} public work(s)")
        is_mr = self.translator.lang == "mr"
        reset_table(self.table)
        self.table.setRowCount(len(rows))

        for i, row in enumerate(rows):
            self.table.setRowHeight(i, 62)
            self.table.setItem(i, 0, QTableWidgetItem(row["work_code"]))

            title = row["title_mr"] if (is_mr and row.get("title_mr")) else row["title_en"]
            v_cnt = int(row.get("verified_votes") or 0)
            f_cnt = int(row.get("flagged_votes") or 0)
            audit_txt = f"  •  👍 {v_cnt} / ⚠️ {f_cnt}" if (v_cnt or f_cnt) else ""
            lbl = QLabel(f"<b>{title}</b><br><span style='color:#64748B;font-size:11px;'>{row['location_text']}{audit_txt}</span>")
            lbl.setWordWrap(True)
            lbl.setContentsMargins(4, 2, 4, 2)
            self.table.setCellWidget(i, 1, lbl)
            self.table.setItem(i, 2, QTableWidgetItem(f"Ward {row['ward']}"))
            self.table.setItem(i, 3, QTableWidgetItem(row["department"]))
            self.table.setItem(i, 4, QTableWidgetItem(f"₹{row['estimated_cost']:,.0f}"))
            self.table.setItem(i, 5, QTableWidgetItem(row["expected_end_date"]))

            p_wrap = QWidget()
            p_lay = QHBoxLayout(p_wrap)
            p_lay.setContentsMargins(6, 6, 6, 6)
            pbar = QProgressBar()
            pbar.setValue(int(row["progress_percent"]))
            pbar.setFormat(f"{row['progress_percent']}%")
            if row["status"] == "Delayed":
                pbar.setStyleSheet("QProgressBar::chunk { background-color: #DC2626; border-radius: 5px; }")
            p_lay.addWidget(pbar)
            self.table.setCellWidget(i, 6, p_wrap)

            self.table.setCellWidget(i, 7, badge_cell(row["status"]))

            photos = row.get("photo_urls") or []
            pix = pixmap_from_src(photos[0]) if photos else None
            if pix:
                ph_wrap = QWidget()
                ph_lay = QHBoxLayout(ph_wrap)
                ph_lay.setContentsMargins(4, 4, 4, 4)
                ph_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
                p_btn = QPushButton()
                p_btn.setFixedSize(54, 34)
                p_btn.setIcon(pix)
                p_btn.setIconSize(QSize(48, 30))
                p_btn.setStyleSheet("border:1px solid #CBD5E1;border-radius:6px;background:white;")
                p_btn.clicked.connect(lambda _=False, p=photos[0], t=row["title_en"]: PhotoLightbox(p, t, self).exec())
                ph_lay.addWidget(p_btn)
                self.table.setCellWidget(i, 8, ph_wrap)
            else:
                self.table.setItem(i, 8, QTableWidgetItem("—"))

            act_wrap = QWidget()
            act_lay = QHBoxLayout(act_wrap)
            act_lay.setContentsMargins(4, 4, 4, 4)
            act_lay.setSpacing(4)
            act_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            edit_btn = QPushButton("Update")
            edit_btn.setStyleSheet("background:#FFF;color:#0F172A;border:1px solid #CBD5E1;border-radius:6px;padding:4px 8px;font-size:11px;")
            edit_btn.clicked.connect(lambda _=False, r=row: self._edit_work(r))
            qr_btn = QPushButton("QR PDF")
            qr_btn.setStyleSheet("background:#ECFDF5;color:#15803D;border:1px solid #86EFAC;border-radius:6px;padding:4px 8px;font-size:11px;font-weight:600;")
            qr_btn.clicked.connect(lambda _=False, r=row: self._export_qr_poster(r))
            act_lay.addWidget(edit_btn)
            act_lay.addWidget(qr_btn)
            self.table.setCellWidget(i, 9, act_wrap)

    def _export_qr_poster(self, row: dict[str, Any]) -> None:
        qr_url = f"http://localhost:5173/#work={row['id']}"
        out = PDFReportService().export_work_qr_poster("Awasari Khurd (अवसरी खुर्द)", row, qr_url)
        self.notify_cb(f"QR Poster saved: {out.name} in exports/", "success")

    def _add_work(self) -> None:
        dlg = NewWorkDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            w = self.repo.create(dlg.get_data())
            self.refresh()
            self.on_data_changed()
            self.notify_cb(f"Work {w['work_code']} added & queued for sync.", "success")

    def _edit_work(self, row: dict[str, Any]) -> None:
        dlg = EditWorkDialog(row, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            data = dlg.get_data()
            self.repo.update_work(row["id"], data)
            self.refresh()
            self.on_data_changed()
            self.notify_cb(f"Updated {row['work_code']} ({data['progress_percent']}% • {data['status']}).", "success")

    def retranslate(self) -> None:
        self.title_lbl.setText(self.translator.tr("works_title"))
        self.sub_lbl.setText(self.translator.tr("works_subtitle"))
        self.add_btn.setText(self.translator.tr("add_new_work"))
        self.refresh()
