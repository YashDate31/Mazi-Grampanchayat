"""Emergency Services Directory Manager (Hospital, Govt Hospital, Police, Fire Brigade, Doctor)."""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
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

from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.i18n.translator import Translator
from app.ui.components.kpi_card import KpiCard
from app.ui.components.smooth_scroll import make_page_scroll, reset_table
from app.ui.components.status_badge import badge_cell


EMERGENCY_CATEGORIES = [
    "Hospital",
    "Govt Hospital",
    "Police",
    "Fire Brigade",
    "Doctor",
    "Ambulance",
    "Disaster Helpline",
]


class EmergencyServiceDialog(QDialog):
    def __init__(self, existing: dict[str, Any] | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Edit Emergency Service" if existing else "Add Emergency Service")
        self.setMinimumWidth(480)
        root = QVBoxLayout(self)
        form = QFormLayout()

        self.name_en = QLineEdit(existing["name_en"] if existing else "")
        self.name_en.setPlaceholderText("e.g. Primary Health Centre (Govt Hospital)")
        self.name_mr = QLineEdit(existing["name_mr"] if existing else "")
        self.name_mr.setPlaceholderText("e.g. प्राथमिक आरोग्य केंद्र")
        self.cat = QComboBox()
        self.cat.addItems(EMERGENCY_CATEGORIES)
        if existing and existing.get("category"):
            self.cat.setCurrentText(existing["category"])
        self.contact = QLineEdit(existing["contact_number"] if existing else "")
        self.contact.setPlaceholderText("Primary Emergency No (e.g. 108, 101, 112, +91...)")
        self.secondary = QLineEdit(existing.get("secondary_number", "") if existing else "")
        self.secondary.setPlaceholderText("Doctor / Inspector / Office Direct No (optional)")
        self.ward = QSpinBox()
        self.ward.setRange(0, 12)
        self.ward.setSpecialValueText("All Wards (0)")
        self.ward.setValue(int(existing.get("ward", 0)) if existing else 0)
        self.availability = QLineEdit(existing.get("availability", "24x7") if existing else "24x7")
        self.address = QLineEdit(existing.get("address", "") if existing else "")
        self.notes = QTextEdit(existing.get("notes", "") if existing else "")
        self.notes.setFixedHeight(56)

        form.addRow("Service Name (EN) *:", self.name_en)
        form.addRow("Service Name (MR):", self.name_mr)
        form.addRow("Category *:", self.cat)
        form.addRow("Emergency Contact No *:", self.contact)
        form.addRow("Doctor / Secondary No:", self.secondary)
        form.addRow("Ward (0 = All):", self.ward)
        form.addRow("Availability:", self.availability)
        form.addRow("Address / Landmark:", self.address)
        form.addRow("Notes / Services:", self.notes)
        root.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch(1)
        c = QPushButton("Cancel")
        c.setObjectName("SecondaryBtn")
        c.clicked.connect(self.reject)
        s = QPushButton("Save Service")
        s.setObjectName("PrimaryBtn")
        s.clicked.connect(self._save)
        btns.addWidget(c)
        btns.addWidget(s)
        root.addLayout(btns)

    def _save(self) -> None:
        if not self.name_en.text().strip() or not self.contact.text().strip():
            QMessageBox.warning(self, "Required", "Service name and emergency contact number are required.")
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "name_en": self.name_en.text().strip(),
            "name_mr": self.name_mr.text().strip() or self.name_en.text().strip(),
            "category": self.cat.currentText(),
            "contact_number": self.contact.text().strip(),
            "secondary_number": self.secondary.text().strip(),
            "ward": self.ward.value(),
            "availability": self.availability.text().strip() or "24x7",
            "address": self.address.text().strip(),
            "notes": self.notes.toPlainText().strip(),
            "is_active": True,
        }


class EmergencyView(QWidget):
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
        self.translator = translator
        self._category = "All"

        root = make_page_scroll(self)
        self.crumb_lbl = QLabel("🏠 Dashboard  ›  Emergency Services")
        self.crumb_lbl.setObjectName("Breadcrumb")
        root.addWidget(self.crumb_lbl)

        hdr = QHBoxLayout()
        col = QVBoxLayout()
        self.title_lbl = QLabel("Emergency & Civic Helpline Directory")
        self.title_lbl.setObjectName("PageTitle")
        self.sub_lbl = QLabel("Manage Hospitals, Govt Hospitals, Doctors, Police, Fire Brigade & Ambulances (synced live to Villager Web)")
        self.sub_lbl.setObjectName("PageSubtitle")
        col.addWidget(self.title_lbl)
        col.addWidget(self.sub_lbl)
        hdr.addLayout(col, 1)

        self.add_btn = QPushButton("+ Add Emergency Service")
        self.add_btn.setObjectName("PrimaryBtn")
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_service)
        hdr.addWidget(self.add_btn)
        root.addLayout(hdr)
        if self.translator:
            tr = self.translator
            def _retranslate(_lang: str = "") -> None:
                self.crumb_lbl.setText(tr.tr("emergency_crumb"))
                self.title_lbl.setText(tr.tr("emergency_title"))
                self.sub_lbl.setText(tr.tr("emergency_subtitle"))
                self.add_btn.setText(tr.tr("emergency_add"))
            tr.language_changed.connect(_retranslate)
            _retranslate()

        kpi_row = QHBoxLayout()
        self.kpi_total = KpiCard("Total Services", "0", "", "#0F172A", "emergency", "#F8FAFC")
        self.kpi_med = KpiCard("Hospitals & Doctors", "0", "", "#DC2626", "emergency", "#FEF2F2")
        self.kpi_sec = KpiCard("Police & Fire", "0", "", "#2563EB", "emergency", "#EFF6FF")
        self.kpi_live = KpiCard("Live on Villager Web", "0", "", "#16A34A", "emergency", "#F0FDF4")
        for c in (self.kpi_total, self.kpi_med, self.kpi_sec, self.kpi_live):
            kpi_row.addWidget(c, 1)
        root.addLayout(kpi_row)

        self.tabs = QTabBar()
        for cat in ["All"] + EMERGENCY_CATEGORIES:
            self.tabs.addTab(cat)
        self.tabs.currentChanged.connect(self._on_tab)
        root.addWidget(self.tabs)

        self.table = QTableWidget(0, 7)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(420)
        self.table.setHorizontalHeaderLabels([
            "Service Name", "Category", "Emergency No", "Doctor / Alt No", "Ward / Availability", "Status", "Actions"
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 125)
        self.table.setColumnWidth(2, 130)
        self.table.setColumnWidth(3, 135)
        self.table.setColumnWidth(4, 130)
        self.table.setColumnWidth(5, 100)
        self.table.setColumnWidth(6, 215)
        root.addWidget(self.table)
        self.refresh()

    def _on_tab(self, idx: int) -> None:
        cats = ["All"] + EMERGENCY_CATEGORIES
        self._category = cats[idx] if idx < len(cats) else "All"
        self.refresh()

    def refresh(self) -> None:
        all_rows = self.repo.list_emergency_services()
        self.kpi_total.update_data("Total Services", str(len(all_rows)), "Directory entries")
        med = sum(1 for r in all_rows if r["category"] in ("Hospital", "Govt Hospital", "Doctor", "Ambulance"))
        sec = sum(1 for r in all_rows if r["category"] in ("Police", "Fire Brigade", "Disaster Helpline"))
        act = sum(1 for r in all_rows if r["is_active"])
        self.kpi_med.update_data("Medical & Ambulance", str(med), "Health support")
        self.kpi_sec.update_data("Police & Fire", str(sec), "Safety units")
        self.kpi_live.update_data("Active on Web", str(act), "Visible to citizens")

        rows = self.repo.list_emergency_services(category=self._category)
        reset_table(self.table)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setRowHeight(i, 62)
            lbl = QLabel(
                f"<b>{r['name_en']}</b><br>"
                f"<span style='color:#64748B;font-size:11px;'>{r['name_mr']} • {r.get('address') or ''}</span>"
            )
            lbl.setWordWrap(True)
            lbl.setContentsMargins(4, 2, 4, 2)
            self.table.setCellWidget(i, 0, lbl)
            self.table.setItem(i, 1, QTableWidgetItem(r["category"]))
            self.table.setItem(i, 2, QTableWidgetItem(r["contact_number"]))
            self.table.setItem(i, 3, QTableWidgetItem(r.get("secondary_number") or "-"))
            w_txt = "All Wards" if not r.get("ward") else f"Ward {r['ward']}"
            self.table.setItem(i, 4, QTableWidgetItem(f"{w_txt}\n{r['availability']}"))
            self.table.setCellWidget(i, 5, badge_cell("Active" if r["is_active"] else "Inactive"))

            act_wrap = QWidget()
            al = QHBoxLayout(act_wrap)
            al.setContentsMargins(4, 4, 4, 4)
            al.setSpacing(4)
            edit_btn = QPushButton("Edit")
            edit_btn.setObjectName("SecondaryBtn")
            edit_btn.clicked.connect(lambda _=False, row=r: self._edit_service(row))
            tgl_btn = QPushButton("Hide" if r["is_active"] else "Show")
            tgl_btn.setObjectName("SecondaryBtn")
            tgl_btn.clicked.connect(lambda _=False, eid=r["id"]: self._toggle_service(eid))
            del_btn = QPushButton("Del")
            del_btn.setObjectName("SecondaryBtn")
            del_btn.clicked.connect(lambda _=False, eid=r["id"], nm=r["name_en"]: self._delete_service(eid, nm))
            al.addWidget(edit_btn)
            al.addWidget(tgl_btn)
            al.addWidget(del_btn)
            self.table.setCellWidget(i, 6, act_wrap)

    def _add_service(self) -> None:
        dlg = EmergencyServiceDialog(None, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            created = self.repo.create_emergency_service(dlg.get_data())
            self.refresh()
            self.on_data_changed()
            self.notify_cb(f"Emergency service '{created['name_en']}' added (live on Villager Web!).", "success")

    def _edit_service(self, row: dict[str, Any]) -> None:
        dlg = EmergencyServiceDialog(row, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.repo.update_emergency_service(row["id"], dlg.get_data())
            self.refresh()
            self.on_data_changed()
            self.notify_cb(f"Updated '{row['name_en']}'.", "success")

    def _toggle_service(self, service_id: str) -> None:
        self.repo.toggle_emergency_active(service_id)
        self.refresh()
        self.on_data_changed()
        self.notify_cb("Emergency service visibility updated.", "info")

    def _delete_service(self, service_id: str, name: str) -> None:
        if QMessageBox.question(self, "Delete Service", f"Delete '{name}' from Emergency directory?") != QMessageBox.StandardButton.Yes:
            return
        self.repo.delete_emergency_service(service_id)
        self.refresh()
        self.on_data_changed()
        self.notify_cb(f"Removed '{name}'.", "warning")
