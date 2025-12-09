"""LangGraph workflow definition and pipeline."""

from datetime import datetime

from langgraph.graph import END, StateGraph

from src.agent.langgraph.nodes import (
    extractor_node,
    researcher_node,
    synthesizer_node,
)
from src.agent.langgraph.state import (
    AgentState,
    create_initial_state,
    meeting_to_dict,
)
from src.config import Settings
from src.db.client import DatabaseClient
from src.integrations.anthropic_llm import AnthropicLLM
from src.integrations.google_calendar import GoogleCalendarClient
from src.integrations.resend_email import ResendEmailer
from src.integrations.tavily_search import TavilyResearcher
from src.models import Dossier, Meeting


def create_meeting_prep_graph() -> StateGraph:
    """
    Build the LangGraph workflow for meeting prep.

    Graph structure:
        [extractor] -> [researcher] -> [synthesizer] -> END

    This is a linear flow, but could be extended with:
    - Conditional edges (skip research if cached)
    - Parallel branches (research people and companies simultaneously)
    - Human-in-the-loop (approve dossier before sending)
    """
    # Create graph with state schema
    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("extractor", extractor_node)
    workflow.add_node("researcher", researcher_node)
    workflow.add_node("synthesizer", synthesizer_node)

    # Define edges (linear flow)
    workflow.set_entry_point("extractor")
    workflow.add_edge("extractor", "researcher")
    workflow.add_edge("researcher", "synthesizer")
    workflow.add_edge("synthesizer", END)

    # Compile and return
    return workflow.compile()


class LangGraphPipeline:
    """
    LangGraph implementation of the meeting prep agent.

    This pipeline uses LangGraph for workflow orchestration, providing:
    - Typed state management
    - Graph visualization
    - Built-in checkpointing (for resume)
    - Easier extension with conditional edges

    Flow:
        Calendar -> [Graph: Extractor -> Researcher -> Synthesizer] -> Emailer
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

        # Build the graph
        self.graph = create_meeting_prep_graph()

    @classmethod
    def from_settings(cls, settings: Settings) -> "LangGraphPipeline":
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

    def _get_config(self) -> dict:
        """Get the config dict to pass to graph nodes."""
        return {
            "configurable": {
                "llm": self.llm,
                "tavily": self.tavily,
                "person_cache": self.db.person_cache,
                "company_cache": self.db.company_cache,
            }
        }

    async def process_meeting(self, meeting: Meeting) -> Dossier:
        """
        Run the graph for a single meeting.

        Args:
            meeting: The meeting to process

        Returns:
            Generated Dossier
        """
        # Create initial state
        initial_state = create_initial_state(
            meeting_dict=meeting_to_dict(meeting),
            user_domain=self.user_domain,
        )

        # Run the graph
        result = await self.graph.ainvoke(
            initial_state,
            config=self._get_config(),
        )

        # Extract dossier from result
        dossier_dict = result["dossier"]
        return Dossier(**dossier_dict)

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
            print(f"  Using LangGraph pipeline")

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

    def get_graph_visualization(self) -> str:
        """Get a Mermaid diagram of the graph."""
        return self.graph.get_graph().draw_mermaid()
