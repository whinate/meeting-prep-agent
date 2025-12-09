"""Configuration management for the Meeting Prep Agent."""

import json
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Google Calendar OAuth
    google_credentials_json: str = Field(
        description="Google OAuth client credentials JSON"
    )
    google_token_json: str = Field(
        default="",
        description="Stored OAuth token JSON (populated after first auth)",
    )

    # Anthropic
    anthropic_api_key: str = Field(description="Anthropic API key")
    anthropic_model: str = Field(
        default="claude-sonnet-4-20250514",
        description="Claude model to use",
    )

    # Tavily
    tavily_api_key: str = Field(description="Tavily search API key")

    # Resend
    resend_api_key: str = Field(description="Resend email API key")
    from_email: str = Field(
        default="dossiers@example.com",
        description="Email address to send dossiers from",
    )

    # Supabase
    supabase_url: str = Field(description="Supabase project URL")
    supabase_key: str = Field(description="Supabase anon/service key")

    # User configuration
    user_email: str = Field(description="Email to send dossiers to")
    user_domain: str = Field(description="User's company domain (to identify external attendees)")
    prep_minutes_before: int = Field(
        default=15,
        description="Minutes before meeting to send dossier",
    )

    # Optional: Proxycurl for LinkedIn
    proxycurl_api_key: str | None = Field(
        default=None,
        description="Proxycurl API key for LinkedIn data",
    )

    @field_validator("google_credentials_json")
    @classmethod
    def validate_google_credentials(cls, v: str) -> str:
        """Ensure Google credentials is valid JSON."""
        if not v:
            raise ValueError("Google credentials JSON is required")
        try:
            json.loads(v)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid Google credentials JSON: {e}")
        return v

    @property
    def google_credentials(self) -> dict:
        """Parse Google credentials JSON."""
        return json.loads(self.google_credentials_json)

    @property
    def google_token(self) -> dict | None:
        """Parse Google token JSON if available."""
        if not self.google_token_json:
            return None
        try:
            return json.loads(self.google_token_json)
        except json.JSONDecodeError:
            return None


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
