"""₹0 Offline Mock AI Service with deterministic Marathi/English NLP + live DB tools."""

from __future__ import annotations

import math
import re
from typing import Any

from app.db.repositories.analytics_repo import AnalyticsRepository
from app.db.repositories.complaint_repo import ComplaintRepository
from app.services.ai.base import (
    AIService,
    ComplaintTriageResult,
    CopilotResponse,
    DuplicateCheckResult,
    DuplicateMatch,
    MonthlyBriefResult,
    NoticeDraftResult,
)


CATEGORY_RULES: list[tuple[tuple[str, ...], str, str, str, int]] = [
    (("water", "pani", "पाणी", "नल", "tap", "tank", "pipeline"), "Water Supply", "Water Dept.", "Urgent", 2),
    (("light", "lamp", "street", "vij", "दिवे", "लाईट", "वीज", "dark"), "Street Light", "Electricity Dept.", "High", 3),
    (("road", "pothole", "rasta", "खड्डे", "रस्ता", "डांबरीकरण"), "Road", "Road Dept.", "High", 5),
    (("garbage", "waste", "kachra", "कचरा", "स्वच्छता", "safai"), "Sanitation", "Sanitation Worker", "Medium", 2),
    (("drain", "gutter", "gatar", "गटार", "नाली", "overflow"), "Drainage", "Gram Sevak", "High", 3),
    (("tree", "branch", "झाड", "फांदी", "environment"), "Environment", "Forestry Dept.", "Medium", 4),
    (("dog", "stray", "animal", "कुत्रे", "जनावरे"), "Animal Control", "Animal Control", "Low", 5),
]


class MockAIService(AIService):
    """Works 100% offline at ₹0 using rule-based NLP + SQLite analytics."""

    def __init__(self, complaint_repo: ComplaintRepository, analytics_repo: AnalyticsRepository) -> None:
        self.complaint_repo = complaint_repo
        self.analytics_repo = analytics_repo

    @property
    def provider_name(self) -> str:
        return "Offline Smart AI (₹0 Built-in)"

    def triage_complaint(self, text: str, image_path: str | None = None) -> ComplaintTriageResult:
        lower = text.lower()
        category = "Other"
        dept = "Gram Sevak"
        priority = "Medium"
        sla = 5
        for keywords, cat, dpt, prio, days in CATEGORY_RULES:
            if any(k in lower for k in keywords):
                category, dept, priority, sla = cat, dpt, prio, days
                break

        photo_note = " Attached photo inspected." if image_path else ""
        clean = text.strip().rstrip(".")
        return ComplaintTriageResult(
            category=category,  # type: ignore[arg-type]
            assigned_department=dept,
            priority=priority,  # type: ignore[arg-type]
            suggested_sla_days=sla,
            english_summary=f"{category} complaint: {clean[:110]}",
            marathi_summary=f"{category} संदर्भातील तक्रार ({dept}): {clean[:90]}",
            ai_reasoning=f"Matched {category} domain keywords and assigned {sla}-day SLA.{photo_note}",
        )

    def detect_duplicates(self, description: str, ward: int) -> DuplicateCheckResult:
        open_rows = self.complaint_repo.list_open_for_ward(ward=ward, days_back=14)
        tokens_a = set(re.findall(r"[\w\u0900-\u097F]+", description.lower()))
        matches: list[DuplicateMatch] = []
        for row in open_rows:
            text_b = f"{row.get('title', '')} {row.get('description', '')}".lower()
            tokens_b = set(re.findall(r"[\w\u0900-\u097F]+", text_b))
            if not tokens_a or not tokens_b:
                continue
            inter = len(tokens_a & tokens_b)
            sim = inter / math.sqrt(len(tokens_a) * len(tokens_b))
            if sim >= 0.35:
                matches.append(
                    DuplicateMatch(
                        complaint_id=row["id"],
                        ticket_number=row["ticket_number"],
                        title=row["title"],
                        status=row["status"],
                        similarity_score=round(float(sim), 2),
                    )
                )
        matches.sort(key=lambda m: m.similarity_score, reverse=True)
        return DuplicateCheckResult(has_potential_duplicate=bool(matches), matches=matches[:3])

    def draft_marathi_notice(self, rough_note: str, category: str = "General") -> NoticeDraftResult:
        note = rough_note.strip()
        title_en = f"{category} Notice: {note[:48].title()}"
        title_mr = f"महत्त्वाची सूचना ({category}): अवसरी खुर्द ग्रामपंचायत"
        body_en = (
            f"All citizens of Gram Panchayat Awasari Khurd are hereby informed that: {note}. "
            "Kindly cooperate with the Panchayat administration."
        )
        body_mr = (
            f"ग्रामपंचायत अवसरी खुर्द मधील सर्व ग्रामस्थांना कळविण्यात येते की, {note}. "
            "कृपया ग्रामपंचायत प्रशासनास सहकार्य करावे."
        )
        sms_mr = f"सूचना (अवसरी खुर्द): {note}"[:160]
        sms_en = f"Notice (Awasari Kh): {note}"[:160]
        return NoticeDraftResult(
            title_en=title_en,
            title_mr=title_mr,
            body_en=body_en,
            body_mr=body_mr,
            sms_text_mr=sms_mr,
            sms_text_en=sms_en,
        )

    def generate_monthly_brief(self, stats_snapshot: dict[str, Any]) -> MonthlyBriefResult:
        c = stats_snapshot["complaints"]
        w = stats_snapshot["works"]
        f = stats_snapshot["finance"]
        overdue = self.analytics_repo.get_overdue_complaints()
        delayed = self.analytics_repo.get_delayed_or_costly_works(status="Delayed")

        exec_en = (
            f"Out of {c['Total']} total complaints, {c['Resolved']} are resolved, {c['In Progress']} are in progress, "
            f"and {c['Pending']} remain pending ({len(overdue)} overdue SLA). "
            f"Among {w['Total']} public works, {w['Completed']} are completed and {w['Delayed']} are delayed. "
            f"Total funds received stand at ₹{f['received']:,.0f} with ₹{f['spent']:,.0f} spent (Balance: ₹{f['balance']:,.0f})."
        )
        exec_mr = (
            f"एकूण {c['Total']} तक्रारींपैकी {c['Resolved']} निकाली निघाल्या असून {c['In Progress']} प्रक्रियेत आणि "
            f"{c['Pending']} प्रलंबित आहेत ({len(overdue)} मुदतबाह्य). "
            f"{w['Total']} विकासकामांपैकी {w['Completed']} पूर्ण व {w['Delayed']} विलंबित आहेत. "
            f"प्राप्त निधी ₹{f['received']:,.0f} पैकी ₹{f['spent']:,.0f} खर्च झाला असून ₹{f['balance']:,.0f} शिल्लक आहे."
        )
        highlights = [
            f"Complaints resolved: {c['Resolved']}/{c['Total']}",
            f"Works completed: {w['Completed']}/{w['Total']}",
            f"Available Panchayat balance: ₹{f['balance']:,.0f}",
        ]
        attention = [f"{o['ticket_number']} (Ward {o['ward']}): {o['title']}" for o in overdue[:4]]
        for d in delayed[:3]:
            attention.append(f"Delayed Work {d['work_code']}: {d['title_en']} ({d['progress_percent']}%)")

        return MonthlyBriefResult(
            period_label="Current Month Review",
            executive_summary_en=exec_en,
            executive_summary_mr=exec_mr,
            key_highlights=highlights,
            overdue_attention_items=attention or ["No overdue items!"],
            recommendations_mr=[
                "मुदतबाह्य तक्रारी तातडीने संबंधित विभागाकडे पाठवून निकाली काढाव्यात.",
                "विलंबित पाणी टाकी कामाचा आढावा ग्रामसभेत घ्यावा.",
            ],
        )

    def ask_copilot(self, query: str, lang: str = "en") -> CopilotResponse:
        q = query.lower()
        tools: list[str] = []

        if any(k in q for k in ("overdue", "sla", "pending", "ward", "complaint", "तक्रार", "प्रलंबित", "water")):
            overdue = self.analytics_repo.get_overdue_complaints()
            by_ward = self.analytics_repo.get_complaint_stats_by_ward()
            tools.extend(["get_overdue_complaints", "get_complaint_stats_by_ward"])
            ward_totals: dict[int, int] = {}
            for row in by_ward:
                if row["status"] in ("Pending", "In Progress"):
                    ward_totals[row["ward"]] = ward_totals.get(row["ward"], 0) + int(row["count"])
            top_ward = max(ward_totals.items(), key=lambda x: x[1])[0] if ward_totals else "N/A"
            lines = [f"- {o['ticket_number']} (Ward {o['ward']}, {o['assigned_department']}): {o['title']}" for o in overdue[:5]]
            overdue_txt = "\n".join(lines) if lines else "None"
            if lang == "mr":
                ans = f"सर्वाधिक प्रलंबित तक्रारी वॉर्ड {top_ward} मध्ये आहेत.\n\nमुदतबाह्य तक्रारी ({len(overdue)}):\n{overdue_txt}"
            else:
                ans = f"Highest open complaint load is in Ward {top_ward}.\n\nOverdue SLA Complaints ({len(overdue)}):\n{overdue_txt}"
            return CopilotResponse(
                answer_text=ans,
                tools_used=tools,
                suggested_followups=["Show delayed works over ₹5 Lakh", "Summarize Panchayat funds"],
            )

        if any(k in q for k in ("work", "delay", "tender", "lakh", "काम", "विलंब")):
            works = self.analytics_repo.get_delayed_or_costly_works(min_cost=500000)
            tools.append("get_delayed_or_costly_works")
            lines = [
                f"- {w['work_code']} (Ward {w['ward']}): {w['title_en']} — ₹{w['estimated_cost']:,.0f} [{w['status']}, {w['progress_percent']}%]"
                for w in works[:5]
            ]
            ans = "Public works >= ₹5 Lakh:\n" + ("\n".join(lines) if lines else "No matching works.")
            return CopilotResponse(
                answer_text=ans,
                tools_used=tools,
                suggested_followups=["Which complaints are overdue?", "Check current fund balance"],
            )

        fin = self.analytics_repo.get_financial_summary()
        tools.append("get_financial_summary")
        ans = (
            f"Financial Summary (2026-27):\n"
            f"• Total Received: ₹{fin['received']:,.0f}\n"
            f"• Total Spent: ₹{fin['spent']:,.0f}\n"
            f"• Available Balance: ₹{fin['balance']:,.0f}"
        )
        return CopilotResponse(
            answer_text=ans,
            tools_used=tools,
            suggested_followups=["Which ward has most pending complaints?", "List delayed works"],
        )
