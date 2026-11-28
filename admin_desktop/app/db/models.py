"""Shared domain models matching supabase/schema.sql."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


@dataclass
class UserSession:
    """Authenticated or Offline Demo official session."""

    user_id: str
    full_name: str
    role: str  # 'staff' | 'gram_sevak' | 'sarpanch' | 'admin'
    department: str = "Administration"
    phone: str = "+91 9876543200"
    is_offline_demo: bool = True

    @property
    def role_display(self) -> str:
        mapping = {
            "sarpanch": "Sarpanch",
            "gram_sevak": "Gram Sevak",
            "staff": "Panchayat Staff",
            "admin": "System Admin",
        }
        return mapping.get(self.role, self.role.title())


@dataclass
class VillageProfile:
    id: str
    village_name_en: str
    village_name_mr: str
    taluka_en: str
    taluka_mr: str
    district_en: str
    district_mr: str
    pincode: str
    total_wards: int
    helpline_phone: str
    updated_at: str = field(default_factory=utc_now_iso)


@dataclass
class Complaint:
    id: str
    ticket_number: str
    citizen_name: str
    citizen_phone: str
    citizen_preferred_lang: str
    ward: int
    location_text: str
    category: str
    title: str
    title_mr: str
    description: str
    description_mr: str
    photo_urls: list[str]
    priority: str
    status: str
    assigned_department: str
    sla_deadline: str
    created_at: str
    updated_at: str
    resolved_at: str | None = None
    resolution_notes: str = ""
    ai_summary_en: str = ""
    ai_summary_mr: str = ""
    ai_reasoning: str = ""
    is_ai_triaged: bool = False
    source_channel: str = "admin"
    embedding: list[float] | None = None

    def to_supabase_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": self.id,
            "ticket_number": self.ticket_number,
            "citizen_name": self.citizen_name,
            "citizen_phone": self.citizen_phone,
            "citizen_preferred_lang": self.citizen_preferred_lang,
            "ward": self.ward,
            "location_text": self.location_text,
            "category": self.category,
            "title": self.title,
            "title_mr": self.title_mr,
            "description": self.description,
            "description_mr": self.description_mr,
            "photo_urls": self.photo_urls,
            "priority": self.priority,
            "status": self.status,
            "assigned_department": self.assigned_department,
            "sla_deadline": self.sla_deadline,
            "resolved_at": self.resolved_at,
            "resolution_notes": self.resolution_notes,
            "ai_summary_en": self.ai_summary_en,
            "ai_summary_mr": self.ai_summary_mr,
            "ai_reasoning": self.ai_reasoning,
            "is_ai_triaged": self.is_ai_triaged,
            "source_channel": self.source_channel,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        if self.embedding:
            payload["embedding"] = self.embedding
        return payload
