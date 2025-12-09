"""Node 1: Extract meeting information."""

from src.integrations.anthropic_llm import AnthropicLLM
from src.models import Company, ExtractedInfo, Meeting, MeetingType


async def extract_meeting_info(
    meeting: Meeting,
    user_domain: str,
    llm: AnthropicLLM,
) -> ExtractedInfo:
    """
    Extract attendees and companies from a meeting.

    This is Node 1 of the pipeline:
    - Filter to external attendees only
    - Extract company domains from emails
    - Use LLM to understand meeting context (type, topics)

    Args:
        meeting: The calendar meeting to analyze
        user_domain: User's company domain (to identify external attendees)
        llm: Anthropic LLM client for context extraction

    Returns:
        ExtractedInfo with attendees, companies, and meeting context
    """
    # Get external attendees
    external_attendees = meeting.get_external_attendees(user_domain)

    # Extract unique companies from attendee domains
    companies = meeting.get_companies(user_domain)

    # Use LLM to extract meeting context
    context = await llm.extract_meeting_context(meeting)

    return ExtractedInfo(
        attendees=external_attendees,
        companies=companies,
        meeting_type=context.get("type", MeetingType.UNKNOWN),
        topics=context.get("topics", []),
        context=context.get("context", ""),
    )
