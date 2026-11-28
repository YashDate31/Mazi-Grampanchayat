"""AI Engine abstraction and strict Pydantic v2 output schemas."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, Field


ComplaintCategory = Literal[
    "Road",
    "Water Supply",
    "Street Light",
    "Sanitation",
    "Drainage",
    "Environment",
    "Animal Control",
    "Other",
]


class ComplaintTriageResult(BaseModel):
    category: ComplaintCategory
    assigned_department: str
    priority: Literal["Low", "Medium", "High", "Urgent"]
    suggested_sla_days: int = Field(ge=1, le=30)
    english_summary: str
    marathi_summary: str
    ai_reasoning: str


class DuplicateMatch(BaseModel):
    complaint_id: str
    ticket_number: str
    title: str
    status: str
    similarity_score: float


class DuplicateCheckResult(BaseModel):
    has_potential_duplicate: bool
    matches: list[DuplicateMatch] = Field(default_factory=list)


class NoticeDraftResult(BaseModel):
    title_en: str
    title_mr: str
    body_en: str
    body_mr: str
    sms_text_mr: str = Field(max_length=160)
    sms_text_en: str = Field(max_length=160)


class MonthlyBriefResult(BaseModel):
    period_label: str
    executive_summary_en: str
    executive_summary_mr: str
    key_highlights: list[str]
    overdue_attention_items: list[str]
    recommendations_mr: list[str]


class CopilotResponse(BaseModel):
    answer_text: str
    tools_used: list[str] = Field(default_factory=list)
    suggested_followups: list[str] = Field(default_factory=list)


class AIService(ABC):
    """Swappable AI Engine interface (Gemini Free Tier or ₹0 Offline Mock)."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    def triage_complaint(self, text: str, image_path: str | None = None) -> ComplaintTriageResult: ...

    @abstractmethod
    def detect_duplicates(self, description: str, ward: int) -> DuplicateCheckResult: ...

    @abstractmethod
    def draft_marathi_notice(self, rough_note: str, category: str = "General") -> NoticeDraftResult: ...

    @abstractmethod
    def generate_monthly_brief(self, stats_snapshot: dict) -> MonthlyBriefResult: ...

    @abstractmethod
    def ask_copilot(self, query: str, lang: str = "en") -> CopilotResponse: ...

    def compute_embedding(self, text: str) -> list[float] | None:
        return None
