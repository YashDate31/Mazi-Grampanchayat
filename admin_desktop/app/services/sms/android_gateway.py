"""₹0 Android SMS Gateway Adapter (HTTP POST over local Wi-Fi/Hotspot)."""

from __future__ import annotations

import json

import httpx

from app.services.sms.base import SMSAdapter, SMSResult


class AndroidGatewayAdapter(SMSAdapter):
    def __init__(self, endpoint_url: str, token: str = "") -> None:
        self.endpoint_url = endpoint_url
        self.token = token

    @property
    def name(self) -> str:
        return "android_gateway"

    @staticmethod
    def _clean_phone(phone: str) -> str:
        raw = phone.strip()
        keep = "".join(ch for ch in raw if ch.isdigit() or ch == "+")
        return keep

    @staticmethod
    def _clean_url(url: str) -> str:
        u = url.strip()
        if u and not u.startswith(("http://", "https://")):
            u = f"http://{u}"
        return u

    def send(self, phone: str, message: str) -> SMSResult:
        url = self._clean_url(self.endpoint_url)
        if not url:
            return SMSResult(False, self.name, "failed", "Gateway URL is empty")
        clean_phone = self._clean_phone(phone)
        digits = "".join(ch for ch in clean_phone if ch.isdigit())
        if len(digits) < 10:
            return SMSResult(False, self.name, "failed", f"Invalid phone '{phone}' (need 10+ digits)")

        headers = {"Content-Type": "application/json; charset=utf-8"}
        token = self.token.strip()
        if token:
            # Traccar SMS Gateway (port 8082) expects the raw Local Service token in Authorization header
            if ":8082" in url or token.lower().startswith("bearer "):
                headers["Authorization"] = token
            else:
                headers["Authorization"] = f"Bearer {token}"
        # Use ensure_ascii=True (\uXXXX escapes) so Android HTTP servers without UTF-8 fallback still decode Marathi cleanly
        payload_bytes = json.dumps({"to": clean_phone, "message": message}, ensure_ascii=True).encode("ascii")
        try:
            resp = httpx.post(
                url,
                content=payload_bytes,
                headers=headers,
                timeout=8.0,
            )
            ok = 200 <= resp.status_code < 300
            detail = f"HTTP {resp.status_code}"
            if not ok and resp.text.strip():
                detail = f"HTTP {resp.status_code}: {resp.text.strip()[:120]}"
            return SMSResult(
                success=ok,
                adapter_name=self.name,
                status="sent" if ok else "failed",
                detail=detail,
            )
        except Exception as exc:
            return SMSResult(success=False, adapter_name=self.name, status="failed", detail=str(exc))
