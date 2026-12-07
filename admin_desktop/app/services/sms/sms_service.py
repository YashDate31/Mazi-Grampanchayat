"""Event-driven SMS Service supporting user-chosen Marathi/English templates."""

from __future__ import annotations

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

    def notify_complaint_created(
        self,
        phone: str,
        ticket_no: str,
        department: str,
        sla_date: str,
        lang: str = "mr",
        complaint_id: str | None = None,
    ) -> SMSResult:
        if lang == "en":
            msg = f"Mazi GP: Complaint {ticket_no} registered. Dept: {department}. SLA: {sla_date[:10]}."
        else:
            msg = f"माझी ग्रामपंचायत: तुमची तक्रार {ticket_no} नोंदवली आहे. विभाग: {department}. मुदत: {sla_date[:10]}."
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
        if lang == "en":
            msg = f"Mazi GP: Complaint {ticket_no} updated to '{status}' ({department})."
        else:
            st_mr = STATUS_MR.get(status, status)
            msg = f"माझी ग्रामपंचायत: तक्रार {ticket_no} ची स्थिती '{st_mr}' झाली आहे ({department})."
        return self._dispatch(phone, msg, "status_updated", "complaints", complaint_id)

    def broadcast_notice(self, message_mr: str, target_audience: str, notice_id: str | None = None) -> SMSResult:
        msg = message_mr[:160]
        target = self.settings.sms_test_phone.strip()
        if self._adapter.name != "mock" and len("".join(c for c in target if c.isdigit())) >= 10:
            return self._dispatch(target, msg, "notice_broadcast", "notices", notice_id)
        return self._dispatch(f"Broadcast({target_audience})", msg, "notice_broadcast", "notices", notice_id)

    def notify_certificate_updated(
        self,
        phone: str,
        app_no: str,
        cert_type: str,
        status: str,
        cert_id: str | None = None,
    ) -> SMSResult:
        st_mr = STATUS_MR.get(status, status)
        msg = f"माझी ग्रामपंचायत: तुमचा {cert_type} अर्ज ({app_no}) '{st_mr}' झाला आहे."
        return self._dispatch(phone, msg[:160], "certificate_updated", "certificate_applications", cert_id)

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
