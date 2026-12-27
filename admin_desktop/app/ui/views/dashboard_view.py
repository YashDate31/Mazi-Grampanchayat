"""Module 1: Dashboard View matching ui design.pdf (Smooth 60fps, Pastel Cards, Scenic Banner)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.db.models import UserSession
from app.db.repositories.analytics_repo import AnalyticsRepository
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.i18n.translator import Translator
from app.ui.components.charts import BarChartWidget, DonutChartWidget, FinanceTrendChartWidget
from app.ui.components.icons import get_icon, get_icon_pixmap, get_village_banner_pixmap
from app.ui.components.kpi_card import KpiCard
from app.ui.components.smooth_scroll import SmoothScrollArea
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
        scroll = SmoothScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        container = QWidget()
        self.root = QVBoxLayout(container)
        self.root.setContentsMargins(18, 16, 18, 20)
        self.root.setSpacing(14)
        scroll.setWidget(container)

        # 1. Welcome Banner with Scenic Village Illustration & Live Clock
        banner = QFrame()
        banner.setObjectName("WelcomeBanner")
        banner.setMinimumHeight(94)
        b_lay = QHBoxLayout(banner)
        b_lay.setContentsMargins(22, 12, 18, 12)
        b_lay.setSpacing(12)

        b_left = QVBoxLayout()
        b_left.setSpacing(3)
        self.welcome_lbl = QLabel()
        self.welcome_lbl.setStyleSheet("font-size: 21px; font-weight: 700; color: #064E3B; background: transparent;")
        self.village_lbl = QLabel()
        self.village_lbl.setStyleSheet("font-size: 12.5px; color: #047857; background: transparent;")
        b_left.addWidget(self.welcome_lbl)
        b_left.addWidget(self.village_lbl)
        b_lay.addLayout(b_left, 1)

        scenic = QLabel()
        scenic.setPixmap(get_village_banner_pixmap(250, 74))
        scenic.setStyleSheet("background: transparent;")
        b_lay.addWidget(scenic)

        date_card = QFrame()
        date_card.setFixedHeight(52)
        date_card.setStyleSheet("background-color: #FFFFFF; border: 1px solid #A7F3D0; border-radius: 10px;")
        dc_lay = QHBoxLayout(date_card)
        dc_lay.setContentsMargins(12, 8, 14, 8)
        dc_lay.setSpacing(8)
        cal_icon = QLabel()
        cal_icon.setPixmap(get_icon_pixmap("calendar", "#1B7F4C", 18))
        self.date_lbl = QLabel()
        self.date_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #0F172A;")
        dc_lay.addWidget(cal_icon)
        dc_lay.addWidget(self.date_lbl)
        b_lay.addWidget(date_card)
        self.root.addWidget(banner)

        # 2. 5 Pastel KPI Summary Cards Row
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_complaints = KpiCard("Total Complaints", "0", "", "#EF4444", "complaints", "#FFF5F5")
        self.kpi_certs = KpiCard("Certificate Applications", "0", "", "#2563EB", "certificates", "#F0F9FF")
        self.kpi_schemes = KpiCard("Active Schemes", "0", "", "#16A34A", "schemes", "#F0FDF4")
        self.kpi_works = KpiCard("Ongoing Works", "0", "", "#D97706", "works", "#FFFBEB")
        self.kpi_meetings = KpiCard("Upcoming Meetings", "0", "", "#7C3AED", "sabha", "#F5F3FF")
        for card in (self.kpi_complaints, self.kpi_certs, self.kpi_schemes, self.kpi_works, self.kpi_meetings):
            kpi_row.addWidget(card, 1)
        self.root.addLayout(kpi_row)

        # 3. Middle Row: Recent Activities (4) | Complaint Status Donut (3) | Scheme Applications Bar (4)
        mid_row = QHBoxLayout()
        mid_row.setSpacing(14)

        act_card = QFrame()
        act_card.setObjectName("Card")
        act_lay = QVBoxLayout(act_card)
        act_lay.setContentsMargins(16, 14, 16, 14)
        act_lay.setSpacing(8)
        act_hdr = QHBoxLayout()
        self.act_title = QLabel("Recent Activities")
        self.act_title.setObjectName("SectionTitle")
        act_view_all = QPushButton("View All →")
        act_view_all.setCursor(Qt.CursorShape.PointingHandCursor)
        act_view_all.setStyleSheet("border:none; color:#1B7F4C; font-weight:600; font-size:12px;")
        act_view_all.clicked.connect(lambda: self.navigate_cb("complaints"))
        act_hdr.addWidget(self.act_title)
        act_hdr.addStretch(1)
        act_hdr.addWidget(act_view_all)
        act_lay.addLayout(act_hdr)
        self.activities_box = QVBoxLayout()
        self.activities_box.setSpacing(6)
        act_lay.addLayout(self.activities_box)
        act_lay.addStretch(1)
        mid_row.addWidget(act_card, 4)

        donut_card = QFrame()
        donut_card.setObjectName("Card")
        donut_lay = QVBoxLayout(donut_card)
        donut_lay.setContentsMargins(16, 14, 16, 14)
        d_hdr = QHBoxLayout()
        self.donut_title = QLabel("Complaint Status")
        self.donut_title.setObjectName("SectionTitle")
        d_pill = QLabel("This Month")
        d_pill.setFixedHeight(24)
        d_pill.setStyleSheet("background:#F8FAFC; border:1px solid #E2E8F0; border-radius:6px; padding:2px 8px; font-size:11px; color:#475569;")
        d_hdr.addWidget(self.donut_title)
        d_hdr.addStretch(1)
        d_hdr.addWidget(d_pill)
        donut_lay.addLayout(d_hdr)
        self.donut_chart = DonutChartWidget(185)
        donut_lay.addWidget(self.donut_chart)
        mid_row.addWidget(donut_card, 3)

        bar_card = QFrame()
        bar_card.setObjectName("Card")
        bar_lay = QVBoxLayout(bar_card)
        bar_lay.setContentsMargins(16, 12, 16, 12)
        b_hdr = QHBoxLayout()
        self.bar_title = QLabel("Scheme Applications")
        self.bar_title.setObjectName("SectionTitle")
        b_pill = QLabel("This Month")
        b_pill.setFixedHeight(24)
        b_pill.setStyleSheet("background:#F8FAFC; border:1px solid #E2E8F0; border-radius:6px; padding:2px 8px; font-size:11px; color:#475569;")
        b_hdr.addWidget(self.bar_title)
        b_hdr.addStretch(1)
        b_hdr.addWidget(b_pill)
        bar_lay.addLayout(b_hdr)
        self.bar_chart = BarChartWidget(185)
        bar_lay.addWidget(self.bar_chart)
        mid_row.addWidget(bar_card, 4)

        self.root.addLayout(mid_row)

        # 4. Bottom Row: Ongoing Works (4) | Financial Overview (4) | Quick Actions (3)
        bot_row = QHBoxLayout()
        bot_row.setSpacing(14)

        works_card = QFrame()
        works_card.setObjectName("Card")
        w_lay = QVBoxLayout(works_card)
        w_lay.setContentsMargins(16, 14, 16, 14)
        w_lay.setSpacing(10)
        w_hdr = QHBoxLayout()
        self.works_title = QLabel("Ongoing Works")
        self.works_title.setObjectName("SectionTitle")
        w_all = QPushButton("View All →")
        w_all.setCursor(Qt.CursorShape.PointingHandCursor)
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
        f_lay.setSpacing(10)
        f_hdr = QHBoxLayout()
        self.fin_title = QLabel("Financial Overview")
        self.fin_title.setObjectName("SectionTitle")
        fy_pill = QLabel("Year 2026-27")
        fy_pill.setFixedHeight(24)
        fy_pill.setStyleSheet("background:#F8FAFC; border:1px solid #E2E8F0; border-radius:6px; padding:2px 8px; font-size:11px; color:#475569;")
        f_hdr.addWidget(self.fin_title)
        f_hdr.addStretch(1)
        f_hdr.addWidget(fy_pill)
        f_lay.addLayout(f_hdr)

        # 3 Financial Mini Cards matching screenshot 2
        mini_row = QHBoxLayout()
        mini_row.setSpacing(8)
        self.fin_rec_lbl = self._make_mini_fin_card("Funds Received", "#16A34A", "#F0FDF4")
        self.fin_exp_lbl = self._make_mini_fin_card("Total Expenses", "#DC2626", "#FFF5F5")
        self.fin_bal_lbl = self._make_mini_fin_card("Balance", "#2563EB", "#F0F9FF")
        for box in (self.fin_rec_lbl[0], self.fin_exp_lbl[0], self.fin_bal_lbl[0]):
            mini_row.addWidget(box, 1)
        f_lay.addLayout(mini_row)

        self.fin_chart = FinanceTrendChartWidget(130)
        f_lay.addWidget(self.fin_chart)
        bot_row.addWidget(fin_card, 4)

        qa_card = QFrame()
        qa_card.setObjectName("Card")
        qa_lay = QVBoxLayout(qa_card)
        qa_lay.setContentsMargins(16, 14, 16, 14)
        qa_lay.setSpacing(10)
        self.qa_title = QLabel("Quick Actions")
        self.qa_title.setObjectName("SectionTitle")
        qa_lay.addWidget(self.qa_title)
        qa_grid = QGridLayout()
        qa_grid.setSpacing(10)

        # Note: escape & as && so Qt never treats it as mnemonic!
        actions = [
            ("Register\nComplaint", "complaints", "#EF4444", "#FFF5F5", "complaints"),
            ("Certificate\nApplication", "certificates", "#2563EB", "#F0F9FF", "certificates"),
            ("Add Scheme", "schemes", "#16A34A", "#F0FDF4", "schemes"),
            ("Add Work", "works", "#D97706", "#FFFBEB", "works"),
            ("Gram Sabha", "sabha", "#7C3AED", "#F5F3FF", "sabha"),
            ("Send Notice", "notices", "#334155", "#F8FAFC", "notices"),
        ]
        for idx, (label, icon_name, fg, bg, target) in enumerate(actions):
            btn = QPushButton(f" {label}")
            btn.setIcon(get_icon(icon_name, fg, 16))
            btn.setIconSize(QSize(16, 16))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setMinimumHeight(52)
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {bg}; color: #0F172A; border: 1px solid #E2E8F0; "
                f"border-radius: 10px; padding: 6px 8px; text-align: left; font-size: 11.5px; font-weight: 600; }}"
                f"QPushButton:hover {{ border-color: {fg}; }}"
            )
            btn.clicked.connect(lambda _=False, t=target: self.navigate_cb(t))
            qa_grid.addWidget(btn, idx // 2, idx % 2)
        qa_lay.addLayout(qa_grid)
        qa_lay.addStretch(1)
        bot_row.addWidget(qa_card, 3)

        self.root.addLayout(bot_row)

        # Live clock timer (updates time only, zero chart redraw overhead)
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(30000)

        self.translator.language_changed.connect(self.refresh)
        self.refresh()

    @staticmethod
    def _make_mini_fin_card(title: str, fg: str, bg: str) -> tuple[QFrame, QLabel]:
        box = QFrame()
        box.setObjectName("MiniFinCard")
        box.setStyleSheet(f"QFrame#MiniFinCard {{ background-color: {bg}; border: 1px solid #E2E8F0; border-radius: 8px; }}")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(10, 7, 10, 7)
        lay.setSpacing(2)
        t = QLabel(title)
        t.setStyleSheet("font-size: 10px; color: #475569; font-weight: 600; border: none; background: transparent;")
        v = QLabel("₹0")
        v.setStyleSheet(f"font-size: 13.5px; color: {fg}; font-weight: 700; border: none; background: transparent;")
        lay.addWidget(t)
        lay.addWidget(v)
        return box, v

    @staticmethod
    def _clear_layout(layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _update_clock(self) -> None:
        self.date_lbl.setText(datetime.now().strftime("%d %B %Y\n%A, %I:%M %p"))

    def refresh(self) -> None:
        self.setUpdatesEnabled(False)
        try:
            self._refresh_inner()
        finally:
            self.setUpdatesEnabled(True)

    def _refresh_inner(self) -> None:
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
        self._update_clock()

        c = snap["complaints"]
        certs = snap["certificates"]
        sch = snap["schemes"]
        wrk = snap["works"]
        fin = snap["finance"]

        self.kpi_complaints.update_data(
            self.translator.tr("total_complaints"),
            str(c["Total"]),
            f"<span style='color:#D97706;'>●</span> {c['Pending']} Pending &nbsp; "
            f"<span style='color:#2563EB;'>●</span> {c['In Progress']} In Progress &nbsp; "
            f"<span style='color:#16A34A;'>●</span> {c['Resolved']} Resolved",
        )
        self.kpi_certs.update_data(
            self.translator.tr("certificate_apps"),
            str(certs["Total"]),
            f"<span style='color:#D97706;'>●</span> {certs['Pending']} Pending &nbsp; "
            f"<span style='color:#16A34A;'>●</span> {certs['Approved']} Approved &nbsp; "
            f"<span style='color:#DC2626;'>●</span> {certs['Rejected']} Rejected",
        )
        self.kpi_schemes.update_data(
            self.translator.tr("active_schemes"),
            str(sch["Active"]),
            f"<span style='color:#16A34A;'>●</span> {sch['Active']} Active &nbsp; "
            f"<span style='color:#DC2626;'>●</span> {sch['Inactive']} Inactive",
        )
        self.kpi_works.update_data(
            self.translator.tr("ongoing_works"),
            str(wrk["Ongoing"]),
            f"<span style='color:#D97706;'>●</span> {wrk.get('InProgress', wrk['Ongoing'])} Active &nbsp; "
            f"<span style='color:#DC2626;'>●</span> {wrk['Delayed']} Delayed &nbsp; "
            f"<span style='color:#16A34A;'>●</span> {wrk['Completed']} Done",
        )
        self.kpi_meetings.update_data(
            self.translator.tr("upcoming_meetings"),
            str(snap["meetings_upcoming"]),
            f"<span style='color:#2563EB;'>●</span> {snap.get('meetings_sabha', 0)} Gram Sabha &nbsp; "
            f"<span style='color:#7C3AED;'>●</span> {snap.get('meetings_committee', 0)} Committee",
        )

        self.act_title.setText(self.translator.tr("recent_activities"))
        self.donut_title.setText(self.translator.tr("complaint_status"))
        self.bar_title.setText(self.translator.tr("scheme_applications"))
        self.works_title.setText(self.translator.tr("ongoing_works"))
        self.fin_title.setText(self.translator.tr("financial_overview"))
        self.qa_title.setText(self.translator.tr("quick_actions"))

        # Recent Activities with colored icon circles
        self._clear_layout(self.activities_box)
        for rc in snap["recent_complaints"]:
            self.activities_box.addWidget(
                self._activity_item(
                    "complaints", "#D97706", "#FEF3C7",
                    f"<b>{rc['ticket_number']}</b> — {rc['title']} (Ward {rc['ward']})",
                    f"By {rc['citizen_name']}",
                    "complaints",
                )
            )
        for rn in snap["recent_notices"]:
            self.activities_box.addWidget(
                self._activity_item(
                    "notices", "#16A34A", "#DCFCE7",
                    f"<b>Notice:</b> {rn['title_en']}",
                    f"Audience: {rn['target_audience']}",
                    "notices",
                )
            )

        self.donut_chart.plot(c)
        self.bar_chart.plot(sch["items"])

        # Ongoing Works with thumbnail + location subtitle + slim bar + % + badge
        self._clear_layout(self.works_list_box)
        for w in wrk["items"][:3]:
            self.works_list_box.addWidget(self._work_row(w))

        self.fin_rec_lbl[1].setText(f"₹{fin['received']/100000:.2f} Lakh")
        self.fin_exp_lbl[1].setText(f"₹{fin['spent']/100000:.2f} Lakh")
        self.fin_bal_lbl[1].setText(f"₹{fin['balance']/100000:.2f} Lakh")
        self.fin_chart.plot(self.scaffold_repo.list_finance())

    def _activity_item(self, icon_name: str, fg: str, bg: str, title_html: str, sub: str, target_tab: str) -> QWidget:
        row = QFrame()
        row.setStyleSheet("border-bottom: 1px solid #F1F5F9;")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(2, 4, 2, 6)
        lay.setSpacing(10)

        ic = QLabel()
        ic.setFixedSize(30, 30)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic.setPixmap(get_icon_pixmap(icon_name, fg, 15))
        ic.setStyleSheet(f"background-color: {bg}; border-radius: 15px; border: none;")

        txt = QLabel(f"{title_html}<br><span style='color:#64748B;font-size:11px;'>{sub}</span>")
        txt.setWordWrap(True)
        txt.setStyleSheet("font-size: 12px; border: none;")
        txt.setCursor(Qt.CursorShape.PointingHandCursor)
        txt.mousePressEvent = lambda _e: self.navigate_cb(target_tab)  # type: ignore[method-assign]

        lay.addWidget(ic)
        lay.addWidget(txt, 1)
        return row

    def _work_row(self, w: dict) -> QWidget:
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(10)

        # Thumbnail
        thumb = QLabel()
        thumb.setFixedSize(46, 40)
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb.setStyleSheet("background-color: #F1F5F9; border: 1px solid #E2E8F0; border-radius: 8px;")
        from app.ui.components.photo_lightbox import pixmap_from_src
        photos = []
        if w.get("photo_urls_json"):
            import json
            photos = json.loads(w["photo_urls_json"])
        pix = pixmap_from_src(photos[0]) if photos else None
        if pix:
            thumb.setPixmap(pix.scaled(46, 40, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
        else:
            thumb.setPixmap(get_icon_pixmap("works", "#1B7F4C", 18))
        lay.addWidget(thumb)

        mid = QVBoxLayout()
        mid.setSpacing(3)
        title = QLabel(f"<b>{w['title_en']}</b> - Ward {w['ward']}")
        title.setStyleSheet("font-size: 12px;")
        sub = QLabel(w["location_text"])
        sub.setStyleSheet("font-size: 10.5px; color: #64748B;")

        bar_row = QHBoxLayout()
        bar_row.setSpacing(8)
        pbar = QProgressBar()
        pbar.setTextVisible(False)
        pbar.setFixedHeight(7)
        pbar.setValue(int(w["progress_percent"]))
        if w["status"] == "Delayed":
            pbar.setStyleSheet("QProgressBar::chunk { background-color: #DC2626; border-radius: 3px; }")
        pct = QLabel(f"{w['progress_percent']}%")
        pct.setStyleSheet("font-size: 11px; font-weight: 600; color: #475569;")
        bar_row.addWidget(pbar, 1)
        bar_row.addWidget(pct)

        mid.addWidget(title)
        mid.addWidget(sub)
        mid.addLayout(bar_row)
        lay.addLayout(mid, 1)

        lay.addWidget(StatusBadge(w["status"]))
        return row
