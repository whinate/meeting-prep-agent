"""LangGraph state schema for the meeting prep agent."""

from datetime import datetime
from typing import TypedDict

from src.models import (
    Attendee,
    Company,
    CompanyResearch,
    Dossier,
    MeetingType,
    PersonResearch,
)


class MeetingDict(TypedDict):
    """Meeting data as a dictionary for state serialization."""

    id: str
    title: str
    start_time: str  # ISO format
    end_time: str  # ISO format
    attendees: list[dict]
    description: str | None
    location: str | None
    meet_link: str | None
    calendar_link: str | None


class AgentState(TypedDict):
    """
    State that flows through the LangGraph workflow.

    This defines all the data that gets passed between nodes.
    Each node can read any field and return updates to specific fields.
    """

    # Input (set at start)
    meeting: MeetingDict
    user_domain: str

    # After extraction (Node 1)
    external_attendees: list[dict]  # Serialized Attendee objects
    companies: list[dict]  # Serialized Company objects
    meeting_type: str  # MeetingType value
    topics: list[str]
    meeting_context: str | None

    # After research (Node 2)
    people_research: list[dict]  # Serialized PersonResearch objects
    company_research: list[dict]  # Serialized CompanyResearch objects

    # After synthesis (Node 3)
    talking_points: list[str]
    risks_and_opportunities: list[str]

    # Final output
    dossier: dict | None  # Serialized Dossier

    # Metadata
    errors: list[str]
    processed_at: str | None  # ISO format


def create_initial_state(
    meeting_dict: MeetingDict,
    user_domain: str,
) -> AgentState:
    """Create the initial state for a graph run."""
    return AgentState(
        meeting=meeting_dict,
        user_domain=user_domain,
        external_attendees=[],
        companies=[],
        meeting_type=MeetingType.UNKNOWN.value,
        topics=[],
        meeting_context=None,
        people_research=[],
        company_research=[],
        talking_points=[],
        risks_and_opportunities=[],
        dossier=None,
        errors=[],
        processed_at=None,
    )


def meeting_to_dict(meeting) -> MeetingDict:
    """Convert a Meeting model to a dictionary for state."""
    return MeetingDict(
        id=meeting.id,
        title=meeting.title,
        start_time=meeting.start_time.isoformat(),
        end_time=meeting.end_time.isoformat(),
        attendees=[a.model_dump() for a in meeting.attendees],
        description=meeting.description,
        location=meeting.location,
        meet_link=meeting.meet_link,
        calendar_link=meeting.calendar_link,
    )


def dict_to_meeting(d: MeetingDict):
    """Convert a dictionary back to a Meeting model."""
    from src.models import Meeting

    return Meeting(
        id=d["id"],
        title=d["title"],
        start_time=datetime.fromisoformat(d["start_time"]),
        end_time=datetime.fromisoformat(d["end_time"]),
        attendees=[Attendee(**a) for a in d["attendees"]],
        description=d.get("description"),
        location=d.get("location"),
        meet_link=d.get("meet_link"),
        calendar_link=d.get("calendar_link"),
    )
