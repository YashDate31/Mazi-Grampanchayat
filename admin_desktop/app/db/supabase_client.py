"""Safe Supabase Python SDK v2 wrapper that degrades gracefully when offline."""

from __future__ import annotations

from typing import Any

from app.config import AppSettings


class SupabaseGateway:
    """Thin wrapper over Supabase client; returns offline errors cleanly."""

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self._client: Any = None
        if settings.has_supabase:
            try:
                from supabase import create_client

                self._client = create_client(settings.supabase_url, settings.supabase_anon_key)
            except Exception:
                self._client = None

    @property
    def is_configured(self) -> bool:
        return self._client is not None

    def sign_in(self, email: str, password: str) -> dict[str, Any]:
        """Authenticate an official via Supabase Auth."""
        if not self._client:
            raise RuntimeError("Supabase is not configured. Use Offline Demo Mode or add keys in .env.")
        res = self._client.auth.sign_in_with_password({"email": email, "password": password})
        user = res.user
        profile = self._client.table("profiles").select("*").eq("id", user.id).maybe_single().execute()
        return {
            "user_id": str(user.id),
            "email": user.email,
            "profile": profile.data or {},
        }

    def health_check(self) -> bool:
        if not self._client:
            return False
        try:
            self._client.table("village_profile").select("id").limit(1).execute()
            return True
        except Exception:
            return False

    NATURAL_KEYS: dict[str, str] = {
        "complaints": "ticket_number",
        "works": "work_code",
        "certificate_applications": "application_no",
        "document_sign_requests": "request_no",
        "citizen_accounts": "voter_id",
        "tax_assessments": "property_no",
    }

    def table_is_empty(self, table: str) -> bool:
        if not self._client:
            return False
        try:
            res = self._client.table(table).select("id").limit(1).execute()
            return len(res.data or []) == 0
        except Exception:
            return False

    def upsert_row(self, table: str, payload: dict[str, Any]) -> None:
        if not self._client:
            raise RuntimeError("Supabase client unavailable.")
        clean = dict(payload)
        nat_col = self.NATURAL_KEYS.get(table)
        if nat_col and clean.get(nat_col):
            try:
                existing = (
                    self._client.table(table)
                    .select("id")
                    .ilike(nat_col, str(clean[nat_col]).strip())
                    .limit(1)
                    .execute()
                )
                if existing.data:
                    clean["id"] = existing.data[0]["id"]
            except Exception:
                pass
        # Shrink huge doc signing re-uploads when updating an already-stored request
        if (
            table == "document_sign_requests"
            and clean.get("status") in ("Signed", "Rejected")
            and len(str(clean.get("original_doc_data_url") or "")) > 350000
        ):
            clean.pop("original_doc_data_url", None)
        self._client.table(table).upsert(clean).execute()

    def insert_row(self, table: str, payload: dict[str, Any]) -> None:
        if not self._client:
            raise RuntimeError("Supabase client unavailable.")
        self._client.table(table).insert(payload).execute()

    def delete_row(self, table: str, row_id: str) -> None:
        if not self._client:
            raise RuntimeError("Supabase client unavailable.")
        self._client.table(table).delete().eq("id", row_id).execute()

    def pull_since(self, table: str, since_iso: str) -> list[dict[str, Any]]:
        if not self._client:
            return []
        res = (
            self._client.table(table)
            .select("*")
            .gt("updated_at", since_iso)
            .order("updated_at")
            .limit(200)
            .execute()
        )
        return res.data or []

    def match_similar_complaints(
        self,
        embedding: list[float],
        ward: int,
        threshold: float = 0.78,
    ) -> list[dict[str, Any]]:
        if not self._client:
            return []
        res = self._client.rpc(
            "match_similar_complaints",
            {
                "query_embedding": embedding,
                "target_ward": ward,
                "match_threshold": threshold,
                "days_back": 14,
                "match_count": 5,
            },
        ).execute()
        return res.data or []
