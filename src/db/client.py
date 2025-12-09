"""Supabase client setup."""

from functools import lru_cache

from supabase import Client, create_client

from src.config import Settings, get_settings


@lru_cache
def get_supabase_client(settings: Settings | None = None) -> Client:
    """Get a cached Supabase client instance."""
    if settings is None:
        settings = get_settings()

    return create_client(
        supabase_url=settings.supabase_url,
        supabase_key=settings.supabase_key,
    )


class DatabaseClient:
    """Wrapper for database operations with typed repositories."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._client: Client | None = None

    @property
    def client(self) -> Client:
        """Lazy-load Supabase client."""
        if self._client is None:
            self._client = get_supabase_client(self.settings)
        return self._client

    @property
    def processed_meetings(self) -> "ProcessedMeetingRepo":
        """Get processed meetings repository."""
        from src.db.repositories import ProcessedMeetingRepo
        return ProcessedMeetingRepo(self.client)

    @property
    def person_cache(self) -> "PersonCacheRepo":
        """Get person cache repository."""
        from src.db.repositories import PersonCacheRepo
        return PersonCacheRepo(self.client)

    @property
    def company_cache(self) -> "CompanyCacheRepo":
        """Get company cache repository."""
        from src.db.repositories import CompanyCacheRepo
        return CompanyCacheRepo(self.client)

    @property
    def user_settings(self) -> "UserSettingsRepo":
        """Get user settings repository."""
        from src.db.repositories import UserSettingsRepo
        return UserSettingsRepo(self.client)
