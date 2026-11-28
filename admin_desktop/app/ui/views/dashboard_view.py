"""Module 1: Dashboard View matching ui design.pdf pages 7 & 14."""

from __future__ import annotations

from datetime import datetime
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.db.models import UserSession
from app.db.repositories.analytics_repo import AnalyticsRepository
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.i18n.translator import Translator
from app.ui.components.charts import BarChartWidget, DonutChartWidget, FinanceTrendChartWidget
from app.ui.components.kpi_card import KpiCard
from app.ui.components.status_badge import StatusBadge


class DashboardView(QWidget):
    def __init__(
        self,
        analytics_repo: AnalyticsRepository,
        scaffold_repo: ScaffoldRepositories,
        translator: Translator,
        session: UserSession,
        navigate_cb: Callable[[str], None],
    ) -> None:
        super().__init__()
        self.analytics_repo = analytics_repo
        self.scaffold_repo = scaffold_repo
        self.translator = translator
        self.session = session
        self.navigate_cb = navigate_cb

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll)

        container = QWidget()
        self.root = QVBoxLayout(container)
        self.root.setContentsMargins(20, 18, 20, 20)
        self.root.setSpacing(16)
        scroll.setWidget(container)

        # 1. Welcome Banner
        banner = QFrame()
        banner.setObjectName("WelcomeBanner")
        b_lay = QHBoxLayout(banner)
        b_lay.setContentsMargins(20, 16, 20, 16)
        b_left = QVBoxLayout()
        self.welcome_lbl = QLabel()
        self.welcome_lbl.setStyleSheet("font-size: 20px; font-weight: 700; color: #064E3B;")
        self.village_lbl = QLabel()
        self.village_lbl.setStyleSheet("font-size: 12.5px; color: #065F46;")
        b_left.addWidget(self.welcome_lbl)
        b_left.addWidget(self.village_lbl)
        b_lay.addLayout(b_left, 1)

        self.date_lbl = QLabel(datetime.now().strftime("%d %B %Y\n%A, %I:%M %p"))
        self.date_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.date_lbl.setStyleSheet(
            "background-color: #FFFFFF; border: 1px solid #A7F3D0; border-radius: 10px; "
            "padding: 8px 14px; font-size: 12px; font-weight: 600; color: #065F46;"
        )
        b_lay.addWidget(self.date_lbl)
        self.root.addWidget(banner)

        # 2. 5 KPI Cards Row
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_complaints = KpiCard("Total Complaints", "0", "", "#DC2626", "📝")
        self.kpi_certs = KpiCard("Certificate Applications", "0", "", "#2563EB", "📄")
        self.kpi_schemes = KpiCard("Active Schemes", "0", "", "#16A34A", "🌱")
        self.kpi_works = KpiCard("Ongoing Works", "0", "", "#D97706", "🏗️")
        self.kpi_meetings = KpiCard("Upcoming Meetings", "0", "", "#7C3AED", "👥")
        for card in (self.kpi_complaints, self.kpi_certs, self.kpi_schemes, self.kpi_works, self.kpi_meetings):
            kpi_row.addWidget(card, 1)
        self.root.addLayout(kpi_row)

        # 3. Middle Row: Recent Activities | Donut Chart | Scheme Applications Bar Chart
        mid_row = QHBoxLayout()
        mid_row.setSpacing(14)

        act_card = QFrame()
        act_card.setObjectName("Card")
        act_lay = QVBoxLayout(act_card)
        act_lay.setContentsMargins(16, 14, 16, 14)
        act_hdr = QHBoxLayout()
        self.act_title = QLabel("Recent Activities")
        self.act_title.setObjectName("SectionTitle")
        act_view_all = QPushButton("View All →")
        act_view_all.setStyleSheet("border:none; color:#1B7F4C; font-weight:600; font-size:12px;")
        act_view_all.clicked.connect(lambda: self.navigate_cb("complaints"))
        act_hdr.addWidget(self.act_title)
        act_hdr.addStretch(1)
        act_hdr.addWidget(act_view_all)
        act_lay.addLayout(act_hdr)
        self.activities_box = QVBoxLayout()
        self.activities_box.setSpacing(8)
        act_lay.addLayout(self.activities_box)
        act_lay.addStretch(1)
        mid_row.addWidget(act_card, 4)

        donut_card = QFrame()
        donut_card.setObjectName("Card")
        donut_lay = QVBoxLayout(donut_card)
        donut_lay.setContentsMargins(16, 14, 16, 14)
        self.donut_title = QLabel("Complaint Status")
        self.donut_title.setObjectName("SectionTitle")
        self.donut_chart = DonutChartWidget()
        donut_lay.addWidget(self.donut_title)
        donut_lay.addWidget(self.donut_chart)
        mid_row.addWidget(donut_card, 3)

        bar_card = QFrame()
        bar_card.setObjectName("Card")
        bar_lay = QVBoxLayout(bar_card)
        bar_lay.setContentsMargins(16, 14, 16, 14)
        self.bar_title = QLabel("Scheme Applications")
        self.bar_title.setObjectName("SectionTitle")
        self.bar_chart = BarChartWidget()
        bar_lay.addWidget(self.bar_title)
        bar_lay.addWidget(self.bar_chart)
        mid_row.addWidget(bar_card, 4)

        self.root.addLayout(mid_row)

        # 4. Bottom Row: Ongoing Works | Financial Overview | Quick Actions
        bot_row = QHBoxLayout()
        bot_row.setSpacing(14)

        works_card = QFrame()
        works_card.setObjectName("Card")
        w_lay = QVBoxLayout(works_card)
        w_lay.setContentsMargins(16, 14, 16, 14)
        w_hdr = QHBoxLayout()
        self.works_title = QLabel("Ongoing Works")
        self.works_title.setObjectName("SectionTitle")
        w_all = QPushButton("View All →")
        w_all.setStyleSheet("border:none; color:#1B7F4C; font-weight:600; font-size:12px;")
        w_all.clicked.connect(lambda: self.navigate_cb("works"))
        w_hdr.addWidget(self.works_title)
        w_hdr.addStretch(1)
        w_hdr.addWidget(w_all)
        w_lay.addLayout(w_hdr)
        self.works_list_box = QVBoxLayout()
        self.works_list_box.setSpacing(10)
        w_lay.addLayout(self.works_list_box)
        w_lay.addStretch(1)
        bot_row.addWidget(works_card, 4)

        fin_card = QFrame()
        fin_card.setObjectName("Card")
        f_lay = QVBoxLayout(fin_card)
        f_lay.setContentsMargins(16, 14, 16, 14)
        self.fin_title = QLabel("Financial Overview (FY 2026-27)")
        self.fin_title.setObjectName("SectionTitle")
        f_lay.addWidget(self.fin_title)
        self.fin_summary_lbl = QLabel()
        self.fin_summary_lbl.setStyleSheet("font-size: 12px; color: #334155;")
        f_lay.addWidget(self.fin_summary_lbl)
        self.fin_chart = FinanceTrendChartWidget()
        f_lay.addWidget(self.fin_chart)
        bot_row.addWidget(fin_card, 4)

        qa_card = QFrame()
        qa_card.setObjectName("Card")
        qa_lay = QVBoxLayout(qa_card)
        qa_lay.setContentsMargins(16, 14, 16, 14)
        self.qa_title = QLabel("Quick Actions")
        self.qa_title.setObjectName("SectionTitle")
        qa_lay.addWidget(self.qa_title)
        qa_grid = QGridLayout()
        qa_grid.setSpacing(8)
        actions = [
            ("📝 Register Complaint", "complaints"),
            ("📄 Certificates", "certificates"),
            ("🌱 Add Scheme", "schemes"),
            ("🏗️ Add Work / Tender", "works"),
            ("👥 Gram Sabha", "sabha"),
            ("🔔 Send Notice / SMS", "notices"),
        ]
        for idx, (label, target) in enumerate(actions):
            btn = QPushButton(label)
            btn.setObjectName("SecondaryBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setMinimumHeight(40)
            btn.clicked.connect(lambda _=False, t=target: self.navigate_cb(t))
            qa_grid.addWidget(btn, idx // 2, idx % 2)
        qa_lay.addLayout(qa_grid)
        qa_lay.addStretch(1)
        bot_row.addWidget(qa_card, 3)

        self.root.addLayout(bot_row)
        self.translator.language_changed.connect(self.refresh)
        self.refresh()

    @staticmethod
    def _clear_layout(layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def refresh(self) -> None:
        snap = self.analytics_repo.dashboard_snapshot()
        village = self.scaffold_repo.get_village_profile()
        is_mr = self.translator.lang == "mr"

        self.welcome_lbl.setText(f"{self.translator.tr('welcome_prefix')}, {self.session.full_name} 👋")
        if is_mr:
            self.village_lbl.setText(
                f"ग्रामपंचायत {village['village_name_mr']}, ता. {village['taluka_mr']}, जि. {village['district_mr']}"
            )
        else:
            self.village_lbl.setText(
                f"Gram Panchayat {village['village_name_en']}, Tal. {village['taluka_en']}, Dist. {village['district_en']}"
            )
        self.date_lbl.setText(datetime.now().strftime("%d %B %Y\n%A, %I:%M %p"))

        c = snap["complaints"]
        certs = snap["certificates"]
        sch = snap["schemes"]
        wrk = snap["works"]
        fin = snap["finance"]

        self.kpi_complaints.update_data(
            self.translator.tr("total_complaints"),
            str(c["Total"]),
            f"● {c['Pending']} Pending  ● {c['In Progress']} In Progress  ● {c['Resolved']} Resolved",
        )
        self.kpi_certs.update_data(
            self.translator.tr("certificate_apps"),
            str(certs["Total"]),
            f"● {certs['Pending']} Pending  ● {certs['Approved']} Approved",
        )
        self.kpi_schemes.update_data(
            self.translator.tr("active_schemes"),
            str(sch["Active"]),
            f"● {sch['Active']} Active  ● {sch['Inactive']} Inactive",
        )
        self.kpi_works.update_data(
            self.translator.tr("ongoing_works"),
            str(wrk["Ongoing"]),
            f"● {wrk['Ongoing']} Ongoing  ● {wrk['Completed']} Completed",
        )
        self.kpi_meetings.update_data(
            self.translator.tr("upcoming_meetings"),
            str(snap["meetings_upcoming"]),
            "Gram Sabha & Committee",
        )

        self.act_title.setText(self.translator.tr("recent_activities"))
        self.donut_title.setText(self.translator.tr("complaint_status"))
        self.bar_title.setText(self.translator.tr("scheme_applications"))
        self.works_title.setText(self.translator.tr("ongoing_works"))
        self.fin_title.setText(self.translator.tr("financial_overview"))
        self.qa_title.setText(self.translator.tr("quick_actions"))

        self._clear_layout(self.activities_box)
        for rc in snap["recent_complaints"]:
            lbl = QLabel(f"🔴 <b>{rc['ticket_number']}</b> — {rc['title']} (Ward {rc['ward']})<br><span style='color:#64748B;font-size:11px;'>By {rc['citizen_name']}</span>")
            lbl.setWordWrap(True)
            lbl.setStyleSheet("padding: 4px 0; border-bottom: 1px solid #F1F5F9; font-size: 12px;")
            self.activities_box.addWidget(lbl)
        for rn in snap["recent_notices"]:
            lbl = QLabel(f"🔔 <b>Notice:</b> {rn['title_en']}<br><span style='color:#64748B;font-size:11px;'>Audience: {rn['target_audience']}</span>")
            lbl.setWordWrap(True)
            lbl.setStyleSheet("padding: 4px 0; border-bottom: 1px solid #F1F5F9; font-size: 12px;")
            self.activities_box.addWidget(lbl)

        self.donut_chart.plot(c)
        self.bar_chart.plot(sch["items"])

        self._clear_layout(self.works_list_box)
        for w in wrk["items"][:3]:
            row_w = QWidget()
            r_lay = QVBoxLayout(row_w)
            r_lay.setContentsMargins(0, 2, 0, 2)
            r_lay.setSpacing(3)
            top = QHBoxLayout()
            t_lbl = QLabel(f"<b>{w['title_en']}</b> <span style='color:#64748B;'>(Ward {w['ward']})</span>")
            t_lbl.setStyleSheet("font-size: 12px;")
            top.addWidget(t_lbl, 1)
            top.addWidget(StatusBadge(w["status"]))
            pbar = QProgressBar()
            pbar.setValue(int(w["progress_percent"]))
            pbar.setFormat(f"{w['progress_percent']}%")
            r_lay.addLayout(top)
            r_lay.addWidget(pbar)
            self.works_list_box.addWidget(row_w)

        self.fin_summary_lbl.setText(
            f"Received: <b>₹{fin['received']/100000:.2f} Lakh</b>  |  "
            f"Spent: <b style='color:#DC2626;'>₹{fin['spent']/100000:.2f} Lakh</b>  |  "
            f"Balance: <b style='color:#15803D;'>₹{fin['balance']/100000:.2f} Lakh</b>"
        )
        self.fin_chart.plot(self.scaffold_repo.list_finance())
