"""Node 2: Research people and companies."""

from src.db.repositories import CompanyCacheRepo, PersonCacheRepo
from src.integrations.tavily_search import TavilyResearcher
from src.models import Attendee, Company, ExtractedInfo, ResearchResults


def _get_company_for_attendee(
    attendee: Attendee,
    companies: list[Company],
) -> str | None:
    """Find company name for an attendee based on domain."""
    for company in companies:
        if attendee.domain == company.domain:
            return company.name
    return None


async def research_meeting(
    extracted: ExtractedInfo,
    tavily: TavilyResearcher,
    person_cache: PersonCacheRepo,
    company_cache: CompanyCacheRepo,
) -> ResearchResults:
    """
    Research all people and companies for a meeting.

    This is Node 2 of the pipeline:
    - Check cache for existing research
    - Call Tavily for new research
    - Store results in cache for future use

    Args:
        extracted: Extracted meeting info (attendees, companies)
        tavily: Tavily search client
        person_cache: Person research cache repository
        company_cache: Company research cache repository

    Returns:
        ResearchResults with people and company research
    """
    people_research = []
    companies_research = []

    # Research people (with cache check)
    for attendee in extracted.attendees:
        # Check cache first
        cached = person_cache.get(attendee.email)
        if cached and not cached.is_expired():
            people_research.append(cached.research_data)
            continue

        # Research via Tavily
        company_name = _get_company_for_attendee(attendee, extracted.companies)
        research = await tavily.research_person(
            email=attendee.email,
            name=attendee.name,
            company=company_name,
        )

        # Cache the result
        person_cache.set(attendee.email, research)
        people_research.append(research)

    # Research companies (with cache check)
    for company in extracted.companies:
        # Check cache first
        cached = company_cache.get(company.domain)
        if cached and not cached.is_expired():
            companies_research.append(cached.research_data)
            continue

        # Research via Tavily
        research = await tavily.research_company(
            domain=company.domain,
            name=company.name,
        )

        # Cache the result
        company_cache.set(company.domain, research)
        companies_research.append(research)

    return ResearchResults(
        people=people_research,
        companies=companies_research,
    )
