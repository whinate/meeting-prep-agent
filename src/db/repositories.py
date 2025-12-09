"""Data access repositories for the Meeting Prep Agent."""

from datetime import datetime, timedelta

from supabase import Client

from src.models import (
    CachedCompanyResearch,
    CachedPersonResearch,
    CompanyResearch,
    Dossier,
    PersonResearch,
    ProcessedMeetingRecord,
)


class ProcessedMeetingRepo:
    """Repository for tracking processed meetings."""

    TABLE = "processed_meetings"

    def __init__(self, client: Client):
        self.client = client

    def is_processed(self, meeting_id: str) -> bool:
        """Check if a meeting has already been processed."""
        result = (
            self.client.table(self.TABLE)
            .select("id")
            .eq("meeting_id", meeting_id)
            .execute()
        )
        return len(result.data) > 0

    def get(self, meeting_id: str) -> ProcessedMeetingRecord | None:
        """Get a processed meeting record."""
        result = (
            self.client.table(self.TABLE)
            .select("*")
            .eq("meeting_id", meeting_id)
            .execute()
        )
        if not result.data:
            return None
        return ProcessedMeetingRecord(**result.data[0])

    def mark_processed(
        self,
        meeting_id: str,
        dossier: Dossier | None,
        success: bool,
        error: str | None = None,
        meeting_title: str | None = None,
        meeting_time: datetime | None = None,
    ) -> ProcessedMeetingRecord:
        """Mark a meeting as processed."""
        data = {
            "meeting_id": meeting_id,
            "meeting_title": meeting_title,
            "meeting_time": meeting_time.isoformat() if meeting_time else None,
            "processed_at": datetime.utcnow().isoformat(),
            "dossier_sent": success,
            "dossier_content": dossier.model_dump(mode="json") if dossier else None,
            "error": error,
        }

        result = (
            self.client.table(self.TABLE)
            .upsert(data, on_conflict="meeting_id")
            .execute()
        )
        return ProcessedMeetingRecord(**result.data[0])

    def get_recent(self, limit: int = 20) -> list[ProcessedMeetingRecord]:
        """Get recent processed meetings."""
        result = (
            self.client.table(self.TABLE)
            .select("*")
            .order("processed_at", desc=True)
            .limit(limit)
            .execute()
        )
        return [ProcessedMeetingRecord(**row) for row in result.data]


class PersonCacheRepo:
    """Repository for caching person research."""

    TABLE = "person_cache"
    DEFAULT_TTL_DAYS = 7

    def __init__(self, client: Client):
        self.client = client

    def get(self, email: str) -> CachedPersonResearch | None:
        """Get cached person research if not expired."""
        result = (
            self.client.table(self.TABLE)
            .select("*")
            .eq("email", email.lower())
            .execute()
        )
        if not result.data:
            return None

        row = result.data[0]
        cached = CachedPersonResearch(
            id=row["id"],
            email=row["email"],
            name=row.get("name"),
            research_data=PersonResearch(**row["research_data"]),
            researched_at=datetime.fromisoformat(row["researched_at"].replace("Z", "+00:00")),
            expires_at=datetime.fromisoformat(row["expires_at"].replace("Z", "+00:00")) if row.get("expires_at") else None,
        )

        # Return None if expired
        if cached.is_expired():
            return None

        return cached

    def set(
        self,
        email: str,
        research: PersonResearch,
        ttl_days: int | None = None,
    ) -> CachedPersonResearch:
        """Cache person research."""
        ttl = ttl_days or self.DEFAULT_TTL_DAYS
        expires_at = datetime.utcnow() + timedelta(days=ttl)

        data = {
            "email": email.lower(),
            "name": research.name,
            "research_data": research.model_dump(mode="json"),
            "researched_at": datetime.utcnow().isoformat(),
            "expires_at": expires_at.isoformat(),
        }

        result = (
            self.client.table(self.TABLE)
            .upsert(data, on_conflict="email")
            .execute()
        )

        row = result.data[0]
        return CachedPersonResearch(
            id=row["id"],
            email=row["email"],
            name=row.get("name"),
            research_data=research,
            researched_at=datetime.fromisoformat(row["researched_at"].replace("Z", "+00:00")),
            expires_at=expires_at,
        )

    def delete(self, email: str) -> bool:
        """Delete cached research for a person."""
        result = (
            self.client.table(self.TABLE)
            .delete()
            .eq("email", email.lower())
            .execute()
        )
        return len(result.data) > 0


class CompanyCacheRepo:
    """Repository for caching company research."""

    TABLE = "company_cache"
    DEFAULT_TTL_DAYS = 1  # Companies change faster (news, etc.)

    def __init__(self, client: Client):
        self.client = client

    def get(self, domain: str) -> CachedCompanyResearch | None:
        """Get cached company research if not expired."""
        result = (
            self.client.table(self.TABLE)
            .select("*")
            .eq("domain", domain.lower())
            .execute()
        )
        if not result.data:
            return None

        row = result.data[0]
        cached = CachedCompanyResearch(
            id=row["id"],
            domain=row["domain"],
            name=row.get("name"),
            research_data=CompanyResearch(**row["research_data"]),
            researched_at=datetime.fromisoformat(row["researched_at"].replace("Z", "+00:00")),
            expires_at=datetime.fromisoformat(row["expires_at"].replace("Z", "+00:00")) if row.get("expires_at") else None,
        )

        # Return None if expired
        if cached.is_expired():
            return None

        return cached

    def set(
        self,
        domain: str,
        research: CompanyResearch,
        ttl_days: int | None = None,
    ) -> CachedCompanyResearch:
        """Cache company research."""
        ttl = ttl_days or self.DEFAULT_TTL_DAYS
        expires_at = datetime.utcnow() + timedelta(days=ttl)

        data = {
            "domain": domain.lower(),
            "name": research.name,
            "research_data": research.model_dump(mode="json"),
            "researched_at": datetime.utcnow().isoformat(),
            "expires_at": expires_at.isoformat(),
        }

        result = (
            self.client.table(self.TABLE)
            .upsert(data, on_conflict="domain")
            .execute()
        )

        row = result.data[0]
        return CachedCompanyResearch(
            id=row["id"],
            domain=row["domain"],
            name=row.get("name"),
            research_data=research,
            researched_at=datetime.fromisoformat(row["researched_at"].replace("Z", "+00:00")),
            expires_at=expires_at,
        )

    def delete(self, domain: str) -> bool:
        """Delete cached research for a company."""
        result = (
            self.client.table(self.TABLE)
            .delete()
            .eq("domain", domain.lower())
            .execute()
        )
        return len(result.data) > 0


class UserSettingsRepo:
    """Repository for user settings."""

    TABLE = "user_settings"

    def __init__(self, client: Client):
        self.client = client

    def get(self, user_email: str) -> dict:
        """Get settings for a user."""
        result = (
            self.client.table(self.TABLE)
            .select("settings")
            .eq("user_email", user_email.lower())
            .execute()
        )
        if not result.data:
            return {}
        return result.data[0].get("settings", {})

    def update(self, user_email: str, settings: dict) -> dict:
        """Update settings for a user (merges with existing)."""
        existing = self.get(user_email)
        merged = {**existing, **settings}

        data = {
            "user_email": user_email.lower(),
            "settings": merged,
        }

        self.client.table(self.TABLE).upsert(data, on_conflict="user_email").execute()

        return merged

    def set(self, user_email: str, settings: dict) -> dict:
        """Replace all settings for a user."""
        data = {
            "user_email": user_email.lower(),
            "settings": settings,
        }

        self.client.table(self.TABLE).upsert(data, on_conflict="user_email").execute()

        return settings
