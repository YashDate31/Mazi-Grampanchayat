"""₹0 Mock SMS Adapter (logs to console & SQLite sms_logs)."""

from __future__ import annotations

from app.services.sms.base import SMSAdapter, SMSResult


class MockSMSAdapter(SMSAdapter):
    @property
    def name(self) -> str:
        return "mock"

    def send(self, phone: str, message: str) -> SMSResult:
        print(f"[MockSMS -> {phone}] {message}")
        return SMSResult(success=True, adapter_name=self.name, status="sent", detail="Logged locally (₹0)")
