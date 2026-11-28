"""Production India DLT SMS Adapters (MSG91 & Fast2SMS) — disabled unless configured."""

from __future__ import annotations

import httpx

from app.services.sms.base import SMSAdapter, SMSResult


class MSG91Adapter(SMSAdapter):
    def __init__(self, auth_key: str, template_id: str) -> None:
        self.auth_key = auth_key
        self.template_id = template_id

    @property
    def name(self) -> str:
        return "msg91"

    def send(self, phone: str, message: str) -> SMSResult:
        if not self.auth_key:
            return SMSResult(False, self.name, "failed", "MSG91_AUTH_KEY not configured")
        try:
            resp = httpx.post(
                "https://control.msg91.com/api/v5/flow/",
                headers={"authkey": self.auth_key, "content-type": "application/json"},
                json={"template_id": self.template_id, "mobiles": phone.replace("+", ""), "message": message},
                timeout=8.0,
            )
            ok = 200 <= resp.status_code < 300
            return SMSResult(ok, self.name, "sent" if ok else "failed", f"HTTP {resp.status_code}")
        except Exception as exc:
            return SMSResult(False, self.name, "failed", str(exc))


class Fast2SMSAdapter(SMSAdapter):
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    @property
    def name(self) -> str:
        return "fast2sms"

    def send(self, phone: str, message: str) -> SMSResult:
        if not self.api_key:
            return SMSResult(False, self.name, "failed", "FAST2SMS_API_KEY not configured")
        digits = "".join(ch for ch in phone if ch.isdigit())[-10:]
        try:
            resp = httpx.post(
                "https://www.fast2sms.com/dev/bulkV2",
                headers={"authorization": self.api_key},
                json={"route": "q", "message": message, "numbers": digits},
                timeout=8.0,
            )
            ok = 200 <= resp.status_code < 300
            return SMSResult(ok, self.name, "sent" if ok else "failed", f"HTTP {resp.status_code}")
        except Exception as exc:
            return SMSResult(False, self.name, "failed", str(exc))
