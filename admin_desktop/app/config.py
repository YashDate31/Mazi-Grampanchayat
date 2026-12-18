"""Application configuration backed by pydantic-settings and .env."""

from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
EXPORTS_DIR = BASE_DIR / "exports"
ASSETS_DIR = Path(__file__).resolve().parent / "assets"


class AppSettings(BaseSettings):
    """Runtime settings with ₹0-budget offline-first defaults."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_mode: str = "offline_demo"
    default_language: str = "en"

    village_name_en: str = "Awasari Khurd"
    village_name_mr: str = "अवसरी खुर्द"
    taluka_en: str = "Ambegaon"
    district_en: str = "Pune"

    supabase_url: str = ""
    supabase_anon_key: str = ""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_embedding_model: str = "text-embedding-004"

    groq_api_key: str = ""
    groq_backup_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

    allow_lan_bridge: bool = False
    portal_base_url: str = "http://localhost:5173"
    office_upi_id: str = "grampanchayat.awasari@sbi"
    admin_pin: str = ""

    sms_adapter: str = "mock"  # mock | android_gateway | msg91 | fast2sms
    android_sms_gateway_url: str = "http://192.168.1.50:8082/"
    android_sms_gateway_token: str = ""
    sms_test_phone: str = ""
    msg91_auth_key: str = ""
    msg91_template_id: str = ""
    fast2sms_api_key: str = ""

    local_db_path: Path = DATA_DIR / "mazi_gp_local.db"

    @property
    def has_supabase(self) -> bool:
        return bool(self.supabase_url.strip() and self.supabase_anon_key.strip())

    @property
    def has_groq(self) -> bool:
        return bool(self.groq_api_key.strip() or self.groq_backup_api_key.strip())

    @property
    def has_gemini(self) -> bool:
        return bool(self.gemini_api_key.strip())


def ensure_runtime_dirs() -> None:
    """Create local data and export directories if missing."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
