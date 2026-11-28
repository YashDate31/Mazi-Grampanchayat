"""Role-based authentication service with ₹0 Offline Demo Mode."""

from __future__ import annotations

from app.db.models import UserSession
from app.db.supabase_client import SupabaseGateway


DEMO_USERS = {
    "Sarpanch (Suresh Patil)": UserSession(
        user_id="demo-sarpanch-01",
        full_name="Suresh Patil",
        role="sarpanch",
        department="Administration",
        phone="+91 9876543201",
        is_offline_demo=True,
    ),
    "Gram Sevak (Priya Deshmukh)": UserSession(
        user_id="demo-sevak-02",
        full_name="Priya Deshmukh",
        role="gram_sevak",
        department="Administration",
        phone="+91 9876543202",
        is_offline_demo=True,
    ),
    "Panchayat Staff (Ramesh Shinde)": UserSession(
        user_id="demo-staff-03",
        full_name="Ramesh Shinde",
        role="staff",
        department="Water Dept.",
        phone="+91 9876543203",
        is_offline_demo=True,
    ),
    "System Admin (Anita Kadam)": UserSession(
        user_id="demo-admin-04",
        full_name="Anita Kadam",
        role="admin",
        department="IT & Portal",
        phone="+91 9876543205",
        is_offline_demo=True,
    ),
}


class AuthService:
    def __init__(self, cloud: SupabaseGateway) -> None:
        self.cloud = cloud

    def login_offline_demo(self, preset_label: str) -> UserSession:
        return DEMO_USERS.get(preset_label, DEMO_USERS["Sarpanch (Suresh Patil)"])

    def login_supabase(self, email: str, password: str) -> UserSession:
        data = self.cloud.sign_in(email, password)
        prof = data.get("profile") or {}
        role = prof.get("role", "staff")
        if role == "citizen":
            raise PermissionError("Citizen accounts cannot access the Official Admin Panel.")
        return UserSession(
            user_id=data["user_id"],
            full_name=prof.get("full_name") or email.split("@")[0].title(),
            role=role,
            department=prof.get("department") or "Administration",
            phone=prof.get("phone") or "",
            is_offline_demo=False,
        )
