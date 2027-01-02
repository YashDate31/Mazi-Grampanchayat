"""Event-driven SMS Service supporting user-chosen Marathi/English templates."""

from __future__ import annotations

from typing import Any

from app.config import AppSettings
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.services.sms.android_gateway import AndroidGatewayAdapter
from app.services.sms.base import SMSAdapter, SMSResult
from app.services.sms.mock_adapter import MockSMSAdapter
from app.services.sms.prod_adapters import Fast2SMSAdapter, MSG91Adapter


STATUS_MR = {
    "Pending": "प्रलंबित",
    "In Progress": "प्रक्रियेत",
    "Resolved": "निकाली",
    "Rejected": "नाकारली",
    "Approved": "मंजूर",
}


class SMSService:
    def __init__(self, settings: AppSettings, scaffold_repo: ScaffoldRepositories) -> None:
        self.settings = settings
        self.repo = scaffold_repo
        self._adapter: SMSAdapter = self._build_adapter(settings)

    def _build_adapter(self, settings: AppSettings) -> SMSAdapter:
        mode = settings.sms_adapter.lower()
        if mode == "android_gateway":
            return AndroidGatewayAdapter(settings.android_sms_gateway_url, settings.android_sms_gateway_token)
        if mode == "msg91":
            return MSG91Adapter(settings.msg91_auth_key, settings.msg91_template_id)
        if mode == "fast2sms":
            return Fast2SMSAdapter(settings.fast2sms_api_key)
        return MockSMSAdapter()

    def set_adapter(self, mode: str) -> None:
        self.settings.sms_adapter = mode
        self._adapter = self._build_adapter(self.settings)

    @property
    def active_adapter_name(self) -> str:
        return self._adapter.name

    def _gp_header(self, lang: str = "mr") -> str:
        vp = self.repo.get_village_profile()
        if lang == "en":
            v_en = (vp.get("village_name_en") or self.settings.village_name_en or "Awasari Khurd").strip()
            return f"Grampanchayat {v_en}"
        v_mr = (vp.get("village_name_mr") or self.settings.village_name_mr or "अवसरी खुर्द").strip()
        return f"ग्रामपंचायत {v_mr}"

    def send_test_sms(self, phone: str | None = None) -> SMSResult:
        hdr = self._gp_header("mr")
        msg = (
            f"【{hdr}】\n"
            "डिजिटल SMS सेवा यशस्वीरित्या सुरू आहे.\n"
            "- माझी ग्रामपंचायत कार्यालय"
        )
        if phone and len("".join(c for c in phone if c.isdigit())) >= 10:
            return self._dispatch(phone, msg, "test_sms", None, None)
        return self.broadcast_notice("डिजिटल SMS चाचणी संदेश यशस्वी.", "Test")

    def notify_complaint_created(
        self,
        phone: str,
        ticket_no: str,
        department: str,
        sla_date: str,
        lang: str = "mr",
        complaint_id: str | None = None,
    ) -> SMSResult:
        hdr = self._gp_header(lang)
        if lang == "en":
            msg = (
                f"[{hdr}]\n"
                f"Complaint Registered: {ticket_no}\n"
                f"Dept: {department}\n"
                f"Est. Resolution: {sla_date[:10]}"
            )
        else:
            msg = (
                f"【{hdr}】\n"
                f"तक्रार नोंदणी यशस्वी!\n"
                f"क्रमांक: {ticket_no}\n"
                f"विभाग: {department}\n"
                f"अपेक्षित मुदत: {sla_date[:10]}"
            )
        return self._dispatch(phone, msg, "complaint_created", "complaints", complaint_id)

    def notify_complaint_updated(
        self,
        phone: str,
        ticket_no: str,
        status: str,
        department: str,
        lang: str = "mr",
        complaint_id: str | None = None,
    ) -> SMSResult:
        hdr = self._gp_header(lang)
        if lang == "en":
            msg = (
                f"[{hdr}]\n"
                f"Complaint Update ({ticket_no})\n"
                f"Status: {status}\n"
                f"Dept: {department}"
            )
        else:
            st_mr = STATUS_MR.get(status, status)
            msg = (
                f"【{hdr}】\n"
                f"तक्रार अद्ययावत ({ticket_no})\n"
                f"स्थिती: {st_mr}\n"
                f"विभाग: {department}"
            )
        return self._dispatch(phone, msg, "status_updated", "complaints", complaint_id)

    def list_broadcast_recipients(self) -> list[str]:
        """Collect deduplicated phone numbers of approved citizens (+ configured test_phone)."""
        seed_demo_last10 = {
            "9876543210", "9822112233", "9765001122",
            "8765432109", "9321654780", "9012345678",
            "7878787878", "9898989898", "9090909090",
        }
        seen_last10: set[str] = set()
        recipients: list[str] = []

        def _add(raw_phone: str) -> None:
            digits = "".join(c for c in (raw_phone or "") if c.isdigit())
            if len(digits) < 10:
                return
            last10 = digits[-10:]
            if self._adapter.name != "mock" and last10 in seed_demo_last10:
                return
            if last10 not in seen_last10:
                seen_last10.add(last10)
                recipients.append(raw_phone.strip())

        if self.settings.sms_test_phone.strip():
            _add(self.settings.sms_test_phone)

        rows = self.repo.db.query_all(
            "SELECT phone FROM citizen_accounts WHERE approval_status = 'Approved' AND TRIM(phone) != ''"
        )
        for r in rows:
            _add(str(r.get("phone") or ""))
        return recipients

    def broadcast_new_scheme(self, scheme: dict[str, Any]) -> list[SMSResult]:
        """Instantly SMS all approved villagers when a new Government Scheme is added."""
        hdr = self._gp_header("mr")
        name = (scheme.get("name_mr") or scheme.get("name_en") or "").strip()
        benefit = (scheme.get("benefit_amount_text") or "").strip()
        elig = (scheme.get("eligibility_mr") or scheme.get("eligibility_en") or "").strip()
        msg = (
            f"【{hdr}】\n"
            f"नवीन योजना: {name}\n"
            f"लाभ: {benefit}\n"
            f"पात्रता: {elig}\n"
            f"अधिक माहितीसाठी पोर्टल पहा."
        )

        recipients = self.list_broadcast_recipients()
        if not recipients:
            if self._adapter.name != "mock":
                detail = "No valid recipient phones (approve a citizen or set Test Phone in Settings)"
                self.repo.insert_sms_log(
                    phone="Broadcast(All Villagers)",
                    body=msg,
                    event_type="scheme_added",
                    adapter=self._adapter.name,
                    status=f"failed: {detail[:60]}",
                    entity_type="schemes",
                    entity_id=scheme.get("id"),
                )
                return [SMSResult(False, self._adapter.name, "failed", detail)]
            return [self._dispatch("Broadcast(All Villagers)", msg, "scheme_added", "schemes", scheme.get("id"))]
        return [
            self._dispatch(phone, msg, "scheme_added", "schemes", scheme.get("id"))
            for phone in recipients
        ]

    def broadcast_notice(self, message_mr: str, target_audience: str, notice_id: str | None = None) -> SMSResult:
        hdr = self._gp_header("mr")
        clean_body = message_mr.strip()
        msg = clean_body if clean_body.startswith("【") else f"【{hdr} — सूचना】\n{clean_body}"
        if self._adapter.name != "mock":
            recipients = self.list_broadcast_recipients()
            if recipients:
                results = [
                    self._dispatch(phone, msg, "notice_broadcast", "notices", notice_id)
                    for phone in recipients
                ]
                failed = [r for r in results if not r.success]
                return failed[0] if failed else results[0]
            detail = "No valid recipient phones (approve a citizen or set Test Phone in Settings)"
            self.repo.insert_sms_log(
                phone=f"Broadcast({target_audience})",
                body=msg,
                event_type="notice_broadcast",
                adapter=self._adapter.name,
                status=f"failed: {detail[:60]}",
                entity_type="notices",
                entity_id=notice_id,
            )
            return SMSResult(False, self._adapter.name, "failed", detail)
        return self._dispatch(f"Broadcast({target_audience})", msg, "notice_broadcast", "notices", notice_id)

    def notify_certificate_updated(
        self,
        phone: str,
        app_no: str,
        cert_type: str,
        status: str,
        cert_id: str | None = None,
    ) -> SMSResult:
        hdr = self._gp_header("mr")
        st_mr = STATUS_MR.get(status, status)
        msg = (
            f"【{hdr}】\n"
            f"दाखला अर्ज स्थिती: {st_mr}\n"
            f"प्रकार: {cert_type}\n"
            f"अर्ज क्र.: {app_no}"
        )
        return self._dispatch(phone, msg, "certificate_updated", "certificate_applications", cert_id)

    def _dispatch(
        self,
        phone: str,
        message: str,
        event_type: str,
        entity_type: str | None,
        entity_id: str | None,
    ) -> SMSResult:
        res = self._adapter.send(phone, message)
        logged_status = res.status if res.success or not res.detail else f"{res.status}: {res.detail[:60]}"
        self.repo.insert_sms_log(
            phone=phone,
            body=message,
            event_type=event_type,
            adapter=res.adapter_name,
            status=logged_status,
            entity_type=entity_type,
            entity_id=entity_id,
        )
        return res
