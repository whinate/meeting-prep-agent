"""Raw pipeline implementation - direct function orchestration."""

from datetime import datetime

from src.agent.raw.extractor import extract_meeting_info
from src.agent.raw.researcher import research_meeting
from src.agent.raw.synthesizer import synthesize_dossier
from src.config import Settings
from src.db.client import DatabaseClient
from src.integrations.anthropic_llm import AnthropicLLM
from src.integrations.google_calendar import GoogleCalendarClient
from src.integrations.resend_email import ResendEmailer
from src.integrations.tavily_search import TavilyResearcher
from src.models import Dossier, Meeting


class RawPipeline:
    """
    Raw implementation of the meeting prep agent.

    This pipeline uses direct function calls with explicit control flow.
    It's simpler to understand but less extensible than the LangGraph version.

    Flow:
        Calendar -> Extractor -> Researcher -> Synthesizer -> Emailer
    """

    def __init__(
        self,
        calendar: GoogleCalendarClient,
        tavily: TavilyResearcher,
        llm: AnthropicLLM,
        emailer: ResendEmailer,
        db: DatabaseClient,
        user_email: str,
        user_domain: str,
    ):
        self.calendar = calendar
        self.tavily = tavily
        self.llm = llm
        self.emailer = emailer
        self.db = db
        self.user_email = user_email
        self.user_domain = user_domain

    @classmethod
    def from_settings(cls, settings: Settings) -> "RawPipeline":
        """Create pipeline from Settings."""
        return cls(
            calendar=GoogleCalendarClient.from_settings(settings),
            tavily=TavilyResearcher(settings.tavily_api_key),
            llm=AnthropicLLM(
                api_key=settings.anthropic_api_key,
                model=settings.anthropic_model,
            ),
            emailer=ResendEmailer(
                api_key=settings.resend_api_key,
                from_email=settings.from_email,
            ),
            db=DatabaseClient(settings),
            user_email=settings.user_email,
            user_domain=settings.user_domain,
        )

    async def process_meeting(self, meeting: Meeting) -> Dossier:
        """
        Run the full pipeline for a single meeting.

        Args:
            meeting: The meeting to process

        Returns:
            Generated Dossier
        """
        # Node 1: Extract attendees and context
        extracted = await extract_meeting_info(
            meeting=meeting,
            user_domain=self.user_domain,
            llm=self.llm,
        )

        # Node 2: Research people and companies
        research = await research_meeting(
            extracted=extracted,
            tavily=self.tavily,
            person_cache=self.db.person_cache,
            company_cache=self.db.company_cache,
        )

        # Node 3: Synthesize the dossier
        dossier = await synthesize_dossier(
            meeting=meeting,
            extracted=extracted,
            research=research,
            llm=self.llm,
        )

        return dossier

    async def run(
        self,
        minutes_ahead: int = 20,
        minutes_behind: int = 15,
        send_email: bool = True,
    ) -> list[Dossier]:
        """
        Main entry point: check calendar and process meetings.

        Args:
            minutes_ahead: Include meetings starting up to this many minutes from now
            minutes_behind: Include meetings starting from this many minutes ago
            send_email: Whether to send the dossier email

        Returns:
            List of generated dossiers
        """
        # Get upcoming meetings
        meetings = self.calendar.get_upcoming_meetings(
            minutes_ahead=minutes_ahead,
            minutes_behind=minutes_behind,
        )

        results = []

        for meeting in meetings:
            # Skip if already processed
            if self.db.processed_meetings.is_processed(meeting.id):
                print(f"Skipping already processed meeting: {meeting.title}")
                continue

            # Skip if no external attendees
            external = meeting.get_external_attendees(self.user_domain)
            if not external:
                print(f"Skipping internal meeting: {meeting.title}")
                continue

            print(f"Processing meeting: {meeting.title}")
            print(f"  External attendees: {len(external)}")

            try:
                # Process the meeting
                dossier = await self.process_meeting(meeting)

                # Send email if enabled
                if send_email:
                    self.emailer.send_dossier(self.user_email, dossier)
                    print(f"  Dossier sent to {self.user_email}")

                # Mark as processed
                self.db.processed_meetings.mark_processed(
                    meeting_id=meeting.id,
                    dossier=dossier,
                    success=True,
                    meeting_title=meeting.title,
                    meeting_time=meeting.start_time,
                )

                results.append(dossier)

            except Exception as e:
                print(f"  Error processing meeting: {e}")
                self.db.processed_meetings.mark_processed(
                    meeting_id=meeting.id,
                    dossier=None,
                    success=False,
                    error=str(e),
                    meeting_title=meeting.title,
                    meeting_time=meeting.start_time,
                )
                raise

        return results

    async def process_meeting_by_id(
        self,
        meeting_id: str,
        send_email: bool = True,
    ) -> Dossier | None:
        """
        Process a specific meeting by ID.

        Args:
            meeting_id: Google Calendar event ID
            send_email: Whether to send the dossier email

        Returns:
            Generated Dossier or None if meeting not found
        """
        meeting = self.calendar.get_meeting_by_id(meeting_id)
        if not meeting:
            print(f"Meeting not found: {meeting_id}")
            return None

        dossier = await self.process_meeting(meeting)

        if send_email:
            self.emailer.send_dossier(self.user_email, dossier)

        return dossier
