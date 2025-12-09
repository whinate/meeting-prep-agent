"""Google Calendar API integration."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from src.config import Settings
from src.models import Attendee, Meeting

# OAuth scopes required for reading calendar
SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


class GoogleCalendarClient:
    """Client for interacting with Google Calendar API."""

    def __init__(
        self,
        credentials_json: str | dict,
        token_json: str | dict | None = None,
        token_path: Path | None = None,
    ):
        """
        Initialize the Google Calendar client.

        Args:
            credentials_json: OAuth client credentials (from Google Cloud Console)
            token_json: Stored OAuth token (from previous auth)
            token_path: Path to save/load token file (for persistence)
        """
        self.credentials_dict = (
            credentials_json if isinstance(credentials_json, dict)
            else json.loads(credentials_json)
        )
        self.token_dict = (
            json.loads(token_json) if isinstance(token_json, str) and token_json
            else token_json
        )
        self.token_path = token_path
        self._service = None
        self._creds = None

    @classmethod
    def from_settings(cls, settings: Settings) -> "GoogleCalendarClient":
        """Create client from Settings."""
        return cls(
            credentials_json=settings.google_credentials,
            token_json=settings.google_token,
        )

    def _get_credentials(self) -> Credentials:
        """Get or refresh OAuth credentials."""
        creds = None

        # Try to load from token dict
        if self.token_dict:
            creds = Credentials.from_authorized_user_info(self.token_dict, SCOPES)

        # Try to load from token file
        if not creds and self.token_path and self.token_path.exists():
            creds = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)

        # Refresh if expired
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            self._save_token(creds)

        # If no valid credentials, need to run OAuth flow
        if not creds or not creds.valid:
            creds = self._run_oauth_flow()
            self._save_token(creds)

        return creds

    def _run_oauth_flow(self) -> Credentials:
        """Run the OAuth flow to get new credentials."""
        flow = InstalledAppFlow.from_client_config(self.credentials_dict, SCOPES)
        creds = flow.run_local_server(port=0)
        return creds

    def _save_token(self, creds: Credentials) -> None:
        """Save credentials to file if path is set."""
        if self.token_path:
            self.token_path.write_text(creds.to_json())

    @property
    def service(self):
        """Get or create the Calendar API service."""
        if self._service is None:
            self._creds = self._get_credentials()
            self._service = build("calendar", "v3", credentials=self._creds)
        return self._service

    def get_upcoming_meetings(
        self,
        minutes_ahead: int = 20,
        minutes_behind: int = 15,
        calendar_id: str = "primary",
    ) -> list[Meeting]:
        """
        Get meetings starting within the specified time window.

        Args:
            minutes_ahead: Include meetings starting up to this many minutes from now
            minutes_behind: Include meetings starting from this many minutes ago
            calendar_id: Calendar to query (default: primary)

        Returns:
            List of Meeting objects
        """
        now = datetime.now(timezone.utc)
        time_min = now - timedelta(minutes=minutes_behind)
        time_max = now + timedelta(minutes=minutes_ahead)

        events_result = (
            self.service.events()
            .list(
                calendarId=calendar_id,
                timeMin=time_min.isoformat(),
                timeMax=time_max.isoformat(),
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )

        events = events_result.get("items", [])
        return [self._parse_event(event) for event in events]

    def get_meetings_in_range(
        self,
        start: datetime,
        end: datetime,
        calendar_id: str = "primary",
    ) -> list[Meeting]:
        """Get all meetings in a date range."""
        events_result = (
            self.service.events()
            .list(
                calendarId=calendar_id,
                timeMin=start.isoformat(),
                timeMax=end.isoformat(),
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )

        events = events_result.get("items", [])
        return [self._parse_event(event) for event in events]

    def get_meeting_by_id(
        self,
        meeting_id: str,
        calendar_id: str = "primary",
    ) -> Meeting | None:
        """Fetch a specific meeting by ID."""
        try:
            event = (
                self.service.events()
                .get(calendarId=calendar_id, eventId=meeting_id)
                .execute()
            )
            return self._parse_event(event)
        except Exception:
            return None

    def _parse_event(self, event: dict) -> Meeting:
        """Convert a Google Calendar event to a Meeting model."""
        # Parse start/end times (handle all-day events)
        start = event.get("start", {})
        end = event.get("end", {})

        if "dateTime" in start:
            start_time = datetime.fromisoformat(start["dateTime"])
            end_time = datetime.fromisoformat(end["dateTime"])
        else:
            # All-day event
            start_time = datetime.fromisoformat(start["date"])
            end_time = datetime.fromisoformat(end["date"])

        # Parse attendees
        attendees = []
        for att in event.get("attendees", []):
            attendees.append(
                Attendee(
                    email=att.get("email", ""),
                    name=att.get("displayName"),
                    is_organizer=att.get("organizer", False),
                    is_self=att.get("self", False),
                )
            )

        # Extract meet link from conferenceData
        meet_link = None
        conference_data = event.get("conferenceData", {})
        for entry_point in conference_data.get("entryPoints", []):
            if entry_point.get("entryPointType") == "video":
                meet_link = entry_point.get("uri")
                break

        return Meeting(
            id=event["id"],
            title=event.get("summary", "Untitled Meeting"),
            start_time=start_time,
            end_time=end_time,
            attendees=attendees,
            description=event.get("description"),
            location=event.get("location"),
            meet_link=meet_link,
            calendar_link=event.get("htmlLink"),
        )

    def get_current_token_json(self) -> str | None:
        """Get the current token as JSON string (for storage)."""
        if self._creds:
            return self._creds.to_json()
        return None
