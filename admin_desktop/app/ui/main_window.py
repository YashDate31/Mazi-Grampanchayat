"""Main Application Window combining Sidebar, TopBar, 12 Views, AI Copilot & Sync Worker."""

from __future__ import annotations

from PySide6.QtCore import QObject, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QCloseEvent, QResizeEvent
from PySide6.QtWidgets import QAbstractItemView, QHBoxLayout, QMainWindow, QStackedWidget, QTableWidget, QVBoxLayout, QWidget

from app.config import AppSettings
from app.db.models import UserSession
from app.db.repositories.analytics_repo import AnalyticsRepository
from app.db.repositories.complaint_repo import ComplaintRepository
from app.db.repositories.notice_repo import NoticeRepository
from app.db.repositories.scheme_repo import SchemeRepository
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.db.repositories.work_repo import WorkRepository
from app.db.sqlite_manager import SQLiteManager
from app.db.sync_engine import SyncEngine, SyncStatusReport
from app.i18n.translator import Translator
from app.services.ai.base import AIService
from app.services.pdf_service import PDFReportService
from app.services.sms.sms_service import SMSService
from app.ui.components.sidebar import SidebarWidget
from app.ui.components.smooth_scroll import install_smooth_scrolling
from app.ui.components.toast import ToastBanner
from app.ui.components.topbar import TopBarWidget
from app.ui.copilot_drawer import CopilotDrawer
from app.ui.views.complaints_view import ComplaintsView
from app.ui.views.dashboard_view import DashboardView
from app.ui.views.doc_signing_view import DocSigningView
from app.ui.views.emergency_view import EmergencyView
from app.ui.views.notices_view import NoticesView
from app.ui.views.phase2_views import CertificatesView, FinanceView, GramSabhaView, UsersView, WasteView
from app.ui.views.reports_view import ReportsView
from app.ui.views.schemes_view import SchemesView
from app.ui.views.settings_view import SettingsView
from app.ui.views.works_view import WorksView


class _SyncWorker(QObject):
    finished = Signal(object)

    def __init__(self, sync_engine: SyncEngine) -> None:
        super().__init__()
        self.sync_engine = sync_engine

    def run(self) -> None:
        try:
            report = self.sync_engine.run_once()
        except Exception as exc:
            report = SyncStatusReport(
                is_online=False,
                pushed_count=0,
                pulled_count=0,
                pending_count=self.sync_engine.db.pending_sync_count(),
                failed_count=self.sync_engine.db.failed_sync_count(),
                message=f"Sync error: {str(exc)[:48]}",
            )
        self.finished.emit(report)


class MainWindow(QMainWindow):
    def __init__(
        self,
        settings: AppSettings,
        db: SQLiteManager,
        sync_engine: SyncEngine,
        translator: Translator,
        session: UserSession,
        ai_service: AIService,
        sms_service: SMSService,
        pdf_service: PDFReportService,
    ) -> None:
        super().__init__()
        self.settings = settings
        self.db = db
        self.sync_engine = sync_engine
        self.translator = translator
        self.session = session
        self._last_online = False
        self._last_sync_msg = "Offline Demo Mode (local SQLite)"

        self.setWindowTitle("Mazi Grampanchayat — Official Admin Panel")
        self.resize(1380, 840)

        self.complaint_repo = ComplaintRepository(db)
        self.work_repo = WorkRepository(db)
        self.notice_repo = NoticeRepository(db)
        self.scheme_repo = SchemeRepository(db)
        self.scaffold_repo = ScaffoldRepositories(db)
        self.analytics_repo = AnalyticsRepository(db)

        central = QWidget()
        central.setObjectName("MainCanvas")
        central.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCentralWidget(central)

        shell_row = QHBoxLayout(central)
        shell_row.setContentsMargins(0, 0, 0, 0)
        shell_row.setSpacing(0)

        self.sidebar = SidebarWidget(translator)
        shell_row.addWidget(self.sidebar)

        mid_col = QVBoxLayout()
        mid_col.setContentsMargins(0, 0, 0, 0)
        mid_col.setSpacing(0)

        self.topbar = TopBarWidget(translator, session)
        mid_col.addWidget(self.topbar)

        self.stack = QStackedWidget()
        mid_col.addWidget(self.stack, 1)
        shell_row.addLayout(mid_col, 1)

        self.copilot = CopilotDrawer(ai_service, translator)
        shell_row.addWidget(self.copilot)

        self.toast = ToastBanner(central)

        self.views: dict[str, QWidget] = {
            "dashboard": DashboardView(self.analytics_repo, self.scaffold_repo, translator, session, self._navigate),
            "complaints": ComplaintsView(self.complaint_repo, ai_service, sms_service, translator, session, self.show_toast, self._on_data_changed),
            "certificates": CertificatesView(self.scaffold_repo, sms_service, self.show_toast, self._on_data_changed, pdf_service, session, translator),
            "doc_signing": DocSigningView(self.scaffold_repo, pdf_service, sms_service, session, self.show_toast, self._on_data_changed, translator),
            "emergency": EmergencyView(self.scaffold_repo, self.show_toast, self._on_data_changed, translator),
            "schemes": SchemesView(self.scheme_repo, translator, self.show_toast, self._on_data_changed, sms_service),
            "finance": FinanceView(self.scaffold_repo, self.show_toast, self._on_data_changed, pdf_service, translator),
            "works": WorksView(self.work_repo, translator, self.show_toast, self._on_data_changed),
            "waste": WasteView(self.scaffold_repo, self.show_toast, translator),
            "sabha": GramSabhaView(self.scaffold_repo, self.show_toast, self._on_data_changed, translator),
            "notices": NoticesView(self.notice_repo, ai_service, sms_service, translator, self.show_toast, self._on_data_changed),
            "reports": ReportsView(self.analytics_repo, self.complaint_repo, self.work_repo, self.scaffold_repo, ai_service, pdf_service, self.show_toast, translator),
            "users": UsersView(self.scaffold_repo, self.show_toast, translator),
            "settings": SettingsView(settings, db, self.scaffold_repo, ai_service, sms_service, self.run_sync, self.show_toast, translator),
        }
        for widget in self.views.values():
            self.stack.addWidget(widget)

        install_smooth_scrolling(self)

        self.sidebar.nav_selected.connect(self._on_nav)
        self.topbar.sidebar_toggled.connect(lambda: self.sidebar.setVisible(not self.sidebar.isVisible()))
        self.topbar.back_clicked.connect(self.go_back)
        self.topbar.forward_clicked.connect(self.go_forward)
        self.topbar.copilot_toggled.connect(lambda: self.copilot.setVisible(not self.copilot.isVisible()))
        self.topbar.sync_clicked.connect(self.run_sync)
        self.topbar.search_submitted.connect(self._on_global_search)
        self.topbar.notifications_clicked.connect(self._show_overdue_alert)

        self._nav_history: list[str] = ["dashboard"]
        self._nav_index: int = 0
        self._nav_from_history: bool = False
        from PySide6.QtGui import QKeySequence, QShortcut
        QShortcut(QKeySequence("Alt+Left"), self).activated.connect(self.go_back)
        QShortcut(QKeySequence("Alt+Right"), self).activated.connect(self.go_forward)
        self._update_nav_buttons()

        self._last_db_token = self.analytics_repo.db_change_token()
        self._sync_in_flight = False
        self._sync_thread: QThread | None = None
        self._sync_worker: _SyncWorker | None = None

        self._watch_timer = QTimer(self)
        self._watch_timer.timeout.connect(self._check_external_updates)
        self._watch_timer.start(2000)

        self._sync_timer = QTimer(self)
        self._sync_timer.timeout.connect(self.run_sync)
        self._sync_timer.start(3500)

        self._refresh_bell()
        QTimer.singleShot(150, self.run_sync)

    def _check_external_updates(self) -> None:
        token = self.analytics_repo.db_change_token()
        if token != self._last_db_token:
            self._last_db_token = token
            self._refresh_bell()
            current = self.stack.currentWidget()
            if hasattr(current, "refresh"):
                current.refresh()  # type: ignore[attr-defined]
            dash = self.views.get("dashboard")
            if dash and dash is not current and hasattr(dash, "refresh"):
                dash.refresh()  # type: ignore[attr-defined]
            self.show_toast("Live update received from Villager Web Portal.", "info")

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self.toast.isVisible():
            self.toast.move(max(20, (self.centralWidget().width() - self.toast.width()) // 2), 72)

    def _update_nav_buttons(self) -> None:
        self.topbar.back_btn.setEnabled(self._nav_index > 0)
        self.topbar.fwd_btn.setEnabled(self._nav_index < len(self._nav_history) - 1)

    def go_back(self) -> None:
        if self._nav_index <= 0:
            return
        self._nav_index -= 1
        self._nav_from_history = True
        try:
            self.sidebar.select_tab(self._nav_history[self._nav_index])
        finally:
            self._nav_from_history = False
        self._update_nav_buttons()

    def go_forward(self) -> None:
        if self._nav_index >= len(self._nav_history) - 1:
            return
        self._nav_index += 1
        self._nav_from_history = True
        try:
            self.sidebar.select_tab(self._nav_history[self._nav_index])
        finally:
            self._nav_from_history = False
        self._update_nav_buttons()

    def _navigate(self, key: str) -> None:
        self.sidebar.select_tab(key)

    def _on_nav(self, key: str) -> None:
        if key in self.views:
            if not self._nav_from_history:
                if self._nav_history[self._nav_index] != key:
                    self._nav_history = self._nav_history[: self._nav_index + 1]
                    self._nav_history.append(key)
                    if len(self._nav_history) > 40:
                        self._nav_history = self._nav_history[-40:]
                    self._nav_index = len(self._nav_history) - 1
                self._update_nav_buttons()
            w = self.views[key]
            if hasattr(w, "refresh"):
                w.refresh()  # type: ignore[attr-defined]
            self.stack.setCurrentWidget(w)

    def _on_global_search(self, query: str) -> None:
        self._navigate("complaints")
        comp_view = self.views["complaints"]
        if isinstance(comp_view, ComplaintsView):
            comp_view.apply_search(query)

    def _show_overdue_alert(self) -> None:
        overdue = self.analytics_repo.get_overdue_complaints()
        self.show_toast(f"{len(overdue)} overdue SLA complaint(s) require immediate attention.", "warning" if overdue else "info")
        if overdue:
            self._navigate("complaints")

    def _on_data_changed(self) -> None:
        self._refresh_bell()
        dash = self.views["dashboard"]
        if isinstance(dash, DashboardView):
            dash.refresh()
        self.topbar.update_sync_badge(
            is_online=self._last_online,
            message=self._last_sync_msg,
            pending=self.db.pending_sync_count(),
        )

    def _refresh_bell(self) -> None:
        overdue = self.analytics_repo.get_overdue_complaints()
        self.topbar.update_bell_count(len(overdue))

    def run_sync(self) -> None:
        """Launch non-blocking background Supabase sync (zero UI freeze)."""
        if self._sync_in_flight:
            return
        self._sync_in_flight = True
        thread = QThread(self)
        worker = _SyncWorker(self.sync_engine)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_sync_finished)
        worker.finished.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        self._sync_thread = thread
        self._sync_worker = worker
        thread.start()

    def _on_sync_finished(self, report: SyncStatusReport) -> None:
        self._sync_in_flight = False
        self._sync_thread = None
        self._sync_worker = None
        self._last_online = report.is_online
        self._last_sync_msg = report.message
        self.topbar.update_sync_badge(report.is_online, report.message, report.pending_count)
        if report.pulled_count > 0:
            self._check_external_updates()

    def closeEvent(self, event: QCloseEvent) -> None:
        self._watch_timer.stop()
        self._sync_timer.stop()
        if self._sync_thread is not None:
            try:
                if self._sync_thread.isRunning():
                    self._sync_thread.quit()
                    self._sync_thread.wait(1200)
            except RuntimeError:
                pass
        super().closeEvent(event)

    def show_toast(self, message: str, kind: str = "success") -> None:
        self.toast.show_message(message, kind)
