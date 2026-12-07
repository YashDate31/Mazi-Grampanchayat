"""₹0 Android SMS Gateway Adapter (HTTP POST over local Wi-Fi/Hotspot)."""

from __future__ import annotations

import httpx

from app.services.sms.base import SMSAdapter, SMSResult


class AndroidGatewayAdapter(SMSAdapter):
    def __init__(self, endpoint_url: str, token: str = "") -> None:
        self.endpoint_url = endpoint_url
        self.token = token

    @property
    def name(self) -> str:
        return "android_gateway"

    def send(self, phone: str, message: str) -> SMSResult:
        headers = {"Content-Type": "application/json"}
        if self.token:
            # Traccar SMS Gateway (port 8082) expects the raw Local Service token in Authorization header
            if ":8082" in self.endpoint_url or self.token.lower().startswith("bearer "):
                headers["Authorization"] = self.token
            else:
                headers["Authorization"] = f"Bearer {self.token}"
        try:
            resp = httpx.post(
                self.endpoint_url,
                json={"to": phone, "message": message},
                headers=headers,
                timeout=6.0,
            )
            ok = 200 <= resp.status_code < 300
            return SMSResult(
                success=ok,
                adapter_name=self.name,
                status="sent" if ok else "failed",
                detail=f"HTTP {resp.status_code}",
            )
        except Exception as exc:
            return SMSResult(success=False, adapter_name=self.name, status="failed", detail=str(exc))
