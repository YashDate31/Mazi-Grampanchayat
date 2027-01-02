"""Module 4: Government Schemes (Yojana) Manager with Edit Modal & Plain-text Checklists."""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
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

from app.db.repositories.scheme_repo import SchemeRepository
from app.i18n.translator import Translator
from app.services.sms.sms_service import SMSService
from app.ui.components.smooth_scroll import make_page_scroll, reset_table
from app.ui.components.status_badge import badge_cell


class SchemeFormDialog(QDialog):
    def __init__(self, existing: dict[str, Any] | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Edit Government Scheme" if existing else "Add Government Scheme (Yojana)")
        self.setMinimumWidth(490)
        root = QVBoxLayout(self)
        form = QFormLayout()

        self.name_en = QLineEdit(existing["name_en"] if existing else "")
        self.name_mr = QLineEdit(existing["name_mr"] if existing else "")
        self.cat = QComboBox()
        self.cat.addItems(["Housing", "Farmer", "Energy", "Water", "Student", "Women", "Health"])
        if existing and existing.get("category"):
            self.cat.setCurrentText(existing["category"])
        self.dept = QLineEdit(existing["department"] if existing else "Rural Development")
        self.benefit = QLineEdit(existing["benefit_amount_text"] if existing else "")
        self.benefit.setPlaceholderText("e.g. ₹1.20 Lakh subsidy")
        self.elig_en = QLineEdit(existing["eligibility_en"] if existing else "")
        self.elig_mr = QLineEdit(existing["eligibility_mr"] if existing else "")
        docs_val = ", ".join(existing["required_documents_en"]) if existing else ""
        self.docs_en = QLineEdit(docs_val)
        self.docs_en.setPlaceholderText("Comma-separated plain text names ONLY (e.g. Aadhaar Copy, 7/12 Extract)")
        self.desc_en = QTextEdit(existing["description_en"] if existing else "")
        self.desc_en.setFixedHeight(55)

        form.addRow("Scheme Name (EN) *:", self.name_en)
        form.addRow("Scheme Name (MR):", self.name_mr)
        form.addRow("Category:", self.cat)
        form.addRow("Department *:", self.dept)
        form.addRow("Benefit Amount *:", self.benefit)
        form.addRow("Eligibility (EN) *:", self.elig_en)
        form.addRow("Eligibility (MR):", self.elig_mr)
        form.addRow("Required Docs (Text):", self.docs_en)
        form.addRow("Description:", self.desc_en)
        root.addLayout(form)

        note = QLabel("🔒 Privacy Rule: Enter document names as plain checklist text only. Never collect ID numbers.")
        note.setStyleSheet("color: #64748B; font-size: 11px;")
        root.addWidget(note)

        btns = QHBoxLayout()
        btns.addStretch(1)
        c = QPushButton("Cancel")
        c.setObjectName("SecondaryBtn")
        c.clicked.connect(self.reject)
        s = QPushButton("Save Scheme")
        s.setObjectName("PrimaryBtn")
        s.clicked.connect(self._save)
        btns.addWidget(c)
        btns.addWidget(s)
        root.addLayout(btns)

    def _save(self) -> None:
        if not self.name_en.text().strip() or not self.benefit.text().strip() or not self.elig_en.text().strip():
            QMessageBox.warning(self, "Required", "Name, benefit amount, and eligibility are required.")
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        docs = [x.strip() for x in self.docs_en.text().split(",") if x.strip()]
        return {
            "name_en": self.name_en.text().strip(),
            "name_mr": self.name_mr.text().strip() or self.name_en.text().strip(),
            "category": self.cat.currentText(),
            "department": self.dept.text().strip(),
            "benefit_amount_text": self.benefit.text().strip(),
            "eligibility_en": self.elig_en.text().strip(),
            "eligibility_mr": self.elig_mr.text().strip() or self.elig_en.text().strip(),
            "eligibility_tags": [self.cat.currentText().lower()],
            "required_documents_en": docs,
            "required_documents_mr": docs,
            "description_en": self.desc_en.toPlainText().strip() or self.elig_en.text().strip(),
            "description_mr": self.elig_mr.text().strip() or self.elig_en.text().strip(),
            "is_active": True,
        }


class SchemesView(QWidget):
    def __init__(
        self,
        repo: SchemeRepository,
        translator: Translator,
        notify_cb: Callable[[str, str], None],
        on_data_changed: Callable[[], None],
        sms_service: SMSService | None = None,
    ) -> None:
        super().__init__()
        self.repo = repo
        self.translator = translator
        self.notify_cb = notify_cb
        self.on_data_changed = on_data_changed
        self.sms_service = sms_service
        self._active_filter = "All"

        root = make_page_scroll(self)

        crumb = QLabel("🏠 Dashboard  ›  Government Schemes (Yojana)")
        crumb.setObjectName("Breadcrumb")
        root.addWidget(crumb)

        hdr = QHBoxLayout()
        col = QVBoxLayout()
        self.title_lbl = QLabel(self.translator.tr("schemes_title"))
        self.title_lbl.setObjectName("PageTitle")
        self.sub_lbl = QLabel(self.translator.tr("schemes_subtitle"))
        self.sub_lbl.setObjectName("PageSubtitle")
        col.addWidget(self.title_lbl)
        col.addWidget(self.sub_lbl)
        hdr.addLayout(col, 1)

        self.add_btn = QPushButton(self.translator.tr("add_scheme"))
        self.add_btn.setObjectName("PrimaryBtn")
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_scheme)
        hdr.addWidget(self.add_btn)
        root.addLayout(hdr)

        self.tabs = QTabBar()
        self.tabs.addTab("All Schemes")
        self.tabs.addTab("Active")
        self.tabs.addTab("Inactive")
        self.tabs.currentChanged.connect(self._on_tab)
        root.addWidget(self.tabs)

        f_card = QFrame()
        f_card.setObjectName("Card")
        f_lay = QHBoxLayout(f_card)
        f_lay.setContentsMargins(12, 10, 12, 10)
        self.search_in = QLineEdit()
        self.search_in.setPlaceholderText("Search scheme name or category...")
        self.search_in.textChanged.connect(self.refresh)
        f_lay.addWidget(self.search_in)
        root.addWidget(f_card)

        self.table = QTableWidget(0, 6)
        self.table.setMinimumHeight(400)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels([
            "Scheme Name", "Category & Dept", "Benefit", "Required Documents Checklist", "Status", "Actions",
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 155)
        self.table.setColumnWidth(2, 130)
        self.table.setColumnWidth(4, 108)
        self.table.setColumnWidth(5, 180)
        root.addWidget(self.table, 1)

        self.translator.language_changed.connect(self.retranslate)
        self.refresh()

    def _on_tab(self, idx: int) -> None:
        self._active_filter = ("All", "Active", "Inactive")[idx]
        self.refresh()

    def refresh(self) -> None:
        rows = self.repo.list_all(search=self.search_in.text(), active_filter=self._active_filter)
        is_mr = self.translator.lang == "mr"
        reset_table(self.table)
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            self.table.setRowHeight(i, 62)
            name = row["name_mr"] if is_mr else row["name_en"]
            elig = (row["eligibility_mr"] if is_mr else row["eligibility_en"])[:55]
            lbl = QLabel(f"<b>{name}</b><br><span style='color:#64748B;font-size:11px;'>{elig}</span>")
            lbl.setWordWrap(True)
            lbl.setContentsMargins(4, 2, 4, 2)
            self.table.setCellWidget(i, 0, lbl)
            self.table.setItem(i, 1, QTableWidgetItem(f"{row['category']}\n{row['department']}"))
            self.table.setItem(i, 2, QTableWidgetItem(row["benefit_amount_text"]))
            docs = row["required_documents_mr"] if is_mr else row["required_documents_en"]
            self.table.setItem(i, 3, QTableWidgetItem(", ".join(docs)))
            self.table.setCellWidget(i, 4, badge_cell("Active" if row["is_active"] else "Inactive"))

            act_wrap = QWidget()
            al = QHBoxLayout(act_wrap)
            al.setContentsMargins(4, 4, 4, 4)
            al.setSpacing(6)
            edit_btn = QPushButton("Edit")
            edit_btn.setObjectName("SecondaryBtn")
            edit_btn.clicked.connect(lambda _=False, r=row: self._edit_scheme(r))
            tgl = QPushButton("Hide" if row["is_active"] else "Show")
            tgl.setObjectName("SecondaryBtn")
            tgl.clicked.connect(lambda _=False, sid=row["id"]: self._toggle(sid))
            al.addWidget(edit_btn)
            al.addWidget(tgl)
            self.table.setCellWidget(i, 5, act_wrap)

    def _add_scheme(self) -> None:
        dlg = SchemeFormDialog(None, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            s = self.repo.create(dlg.get_data())
            sent_info = ""
            toast_kind = "success"
            if self.sms_service:
                results = self.sms_service.broadcast_new_scheme(s)
                ok_cnt = sum(1 for r in results if r.success)
                if ok_cnt == len(results):
                    sent_info = f" SMS sent to {ok_cnt}/{len(results)} villager(s) via {self.sms_service.active_adapter_name}."
                else:
                    first_err = next((r.detail for r in results if not r.success), "failed")
                    sent_info = f" SMS sent to {ok_cnt}/{len(results)} ({self.sms_service.active_adapter_name}): {first_err}"
                    toast_kind = "warning"
            self.refresh()
            self.on_data_changed()
            self.notify_cb(f"Scheme '{s['name_en']}' added.{sent_info}", toast_kind)

    def _edit_scheme(self, row: dict[str, Any]) -> None:
        dlg = SchemeFormDialog(row, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.repo.update_scheme(row["id"], dlg.get_data())
            self.refresh()
            self.on_data_changed()
            self.notify_cb(f"Scheme '{row['name_en']}' updated.", "success")

    def _toggle(self, scheme_id: str) -> None:
        self.repo.toggle_active(scheme_id)
        self.refresh()
        self.on_data_changed()
        self.notify_cb("Scheme visibility updated.", "info")

    def retranslate(self) -> None:
        self.title_lbl.setText(self.translator.tr("schemes_title"))
        self.sub_lbl.setText(self.translator.tr("schemes_subtitle"))
        self.add_btn.setText(self.translator.tr("add_scheme"))
        self.refresh()
