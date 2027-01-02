"""Entry point for Mazi Grampanchayat Official Admin Desktop Software."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QDialog

from app.config import ASSETS_DIR, AppSettings, ensure_runtime_dirs
from app.db.repositories.analytics_repo import AnalyticsRepository
from app.db.repositories.complaint_repo import ComplaintRepository
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.db.seed_data import seed_if_empty
from app.db.sqlite_manager import SQLiteManager
from app.db.supabase_client import SupabaseGateway
from app.db.sync_engine import SyncEngine
from app.i18n.translator import Translator
from app.services.ai.gemini_service import GeminiAIService
from app.services.auth_service import AuthService
from app.services.local_bridge import start_local_bridge_thread
from app.services.pdf_service import PDFReportService
from app.services.sms.sms_service import SMSService
from app.ui.login_dialog import LoginDialog
from app.ui.main_window import MainWindow


def main() -> int:
    ensure_runtime_dirs()
    settings = AppSettings()

    qt_app = QApplication(sys.argv)
    qt_app.setStyle("Fusion")
    qt_app.setApplicationName("Mazi Grampanchayat Admin")

    qss_path = ASSETS_DIR / "styles" / "theme.qss"
    if qss_path.exists():
        qt_app.setStyleSheet(qss_path.read_text(encoding="utf-8"))

    # Initialize local SQLite mirror & seed realistic Awasari Khurd demo data
    db = SQLiteManager(settings.local_db_path)
    seed_if_empty(db)

    cloud = SupabaseGateway(settings)
    sync_engine = SyncEngine(db, cloud)
    translator = Translator(settings.default_language)
    complaint_repo = ComplaintRepository(db)
    analytics_repo = AnalyticsRepository(db)
    scaffold_repo = ScaffoldRepositories(db)
    scaffold_repo.load_sms_settings(settings)

    ai_service = GeminiAIService(settings, complaint_repo, analytics_repo, cloud)
    sms_service = SMSService(settings, scaffold_repo)
    bridge_host = "0.0.0.0" if settings.allow_lan_bridge else "127.0.0.1"
    start_local_bridge_thread(db, port=8787, ai_service=ai_service, host=bridge_host, sms_service=sms_service)

    auth_service = AuthService(cloud)
    login = LoginDialog(auth_service, expected_pin=settings.admin_pin)
    if login.exec() != QDialog.DialogCode.Accepted or not login.session:
        db.close()
        return 0

    pdf_service = PDFReportService()

    window = MainWindow(
        settings=settings,
        db=db,
        sync_engine=sync_engine,
        translator=translator,
        session=login.session,
        ai_service=ai_service,
        sms_service=sms_service,
        pdf_service=pdf_service,
    )
    window.show()
    exit_code = qt_app.exec()
    db.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
