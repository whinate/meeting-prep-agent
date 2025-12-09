"""LangGraph node implementations."""

from datetime import datetime
from typing import Any

from langchain_core.runnables import RunnableConfig

from src.agent.langgraph.state import AgentState, dict_to_meeting
from src.models import (
    Attendee,
    Company,
    CompanyResearch,
    MeetingType,
    PersonResearch,
)


async def extractor_node(
    state: AgentState,
    config: RunnableConfig,
) -> dict[str, Any]:
    """
    Node 1: Extract attendees and companies from the meeting.

    Reads:
        - state["meeting"]: The meeting to analyze
        - state["user_domain"]: User's company domain

    Returns:
        Updates to: external_attendees, companies, meeting_type, topics, meeting_context
    """
    # Get dependencies from config
    llm = config["configurable"]["llm"]

    # Reconstruct Meeting object
    meeting = dict_to_meeting(state["meeting"])
    user_domain = state["user_domain"]

    # Get external attendees
    external = meeting.get_external_attendees(user_domain)

    # Get companies
    companies = meeting.get_companies(user_domain)

    # Use LLM to extract context
    context = await llm.extract_meeting_context(meeting)

    return {
        "external_attendees": [a.model_dump() for a in external],
        "companies": [c.model_dump() for c in companies],
        "meeting_type": context.get("type", MeetingType.UNKNOWN).value,
        "topics": context.get("topics", []),
        "meeting_context": context.get("context", ""),
    }


async def researcher_node(
    state: AgentState,
    config: RunnableConfig,
) -> dict[str, Any]:
    """
    Node 2: Research people and companies.

    Reads:
        - state["external_attendees"]: People to research
        - state["companies"]: Companies to research

    Returns:
        Updates to: people_research, company_research
    """
    # Get dependencies from config
    tavily = config["configurable"]["tavily"]
    person_cache = config["configurable"]["person_cache"]
    company_cache = config["configurable"]["company_cache"]

    # Reconstruct objects
    attendees = [Attendee(**a) for a in state["external_attendees"]]
    companies = [Company(**c) for c in state["companies"]]

    people_research = []
    company_research = []

    # Research people
    for attendee in attendees:
        # Check cache
        cached = person_cache.get(attendee.email)
        if cached and not cached.is_expired():
            people_research.append(cached.research_data.model_dump())
            continue

        # Find company name for this attendee
        company_name = None
        for company in companies:
            if attendee.domain == company.domain:
                company_name = company.name
                break

        # Research via Tavily
        research = await tavily.research_person(
            email=attendee.email,
            name=attendee.name,
            company=company_name,
        )

        # Cache result
        person_cache.set(attendee.email, research)
        people_research.append(research.model_dump())

    # Research companies
    for company in companies:
        # Check cache
        cached = company_cache.get(company.domain)
        if cached and not cached.is_expired():
            company_research.append(cached.research_data.model_dump())
            continue

        # Research via Tavily
        research = await tavily.research_company(
            domain=company.domain,
            name=company.name,
        )

        # Cache result
        company_cache.set(company.domain, research)
        company_research.append(research.model_dump())

    return {
        "people_research": people_research,
        "company_research": company_research,
    }


async def synthesizer_node(
    state: AgentState,
    config: RunnableConfig,
) -> dict[str, Any]:
    """
    Node 3: Synthesize the dossier.

    Reads:
        - state["meeting"]: Meeting info
        - state["people_research"]: Research on attendees
        - state["company_research"]: Research on companies
        - state["meeting_type"]: Type of meeting
        - state["topics"]: Meeting topics

    Returns:
        Updates to: talking_points, risks_and_opportunities, dossier, processed_at
    """
    # Get dependencies from config
    llm = config["configurable"]["llm"]

    # Reconstruct objects
    meeting = dict_to_meeting(state["meeting"])
    people = [PersonResearch(**p) for p in state["people_research"]]
    companies = [CompanyResearch(**c) for c in state["company_research"]]
    meeting_type = MeetingType(state["meeting_type"])
    topics = state["topics"]

    # Generate talking points and risks
    talking_points, risks_opps = await llm.synthesize_dossier(
        meeting=meeting,
        people=people,
        companies=companies,
        meeting_type=meeting_type,
        topics=topics,
    )

    # Build dossier
    from src.models import Dossier

    dossier = Dossier(
        meeting=meeting,
        meeting_type=meeting_type,
        meeting_context=state.get("meeting_context"),
        people=people,
        companies=companies,
        talking_points=talking_points,
        risks_and_opportunities=risks_opps,
        generated_at=datetime.utcnow(),
    )

    return {
        "talking_points": talking_points,
        "risks_and_opportunities": risks_opps,
        "dossier": dossier.model_dump(mode="json"),
        "processed_at": datetime.utcnow().isoformat(),
    }
