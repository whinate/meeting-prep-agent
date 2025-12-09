"""Anthropic Claude API integration for LLM tasks."""

import json

from anthropic import Anthropic

from src.models import (
    CompanyResearch,
    Meeting,
    MeetingType,
    PersonResearch,
)


class AnthropicLLM:
    """LLM wrapper for Anthropic Claude."""

    def __init__(
        self,
        api_key: str,
        model: str = "claude-sonnet-4-20250514",
    ):
        self.client = Anthropic(api_key=api_key)
        self.model = model

    def _call(
        self,
        system: str,
        user: str,
        max_tokens: int = 1024,
    ) -> str:
        """Make a synchronous API call."""
        response = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return response.content[0].text

    async def extract_meeting_context(
        self,
        meeting: Meeting,
    ) -> dict:
        """
        Extract key context from a meeting invite.

        Returns:
            dict with keys: type, topics, context
        """
        system = """You are an assistant that analyzes meeting invites to extract context.
Given a meeting title and description, identify:
1. The type of meeting (sales_call, interview, partnership, investor, customer_success, vendor, networking, or unknown)
2. Key topics or agenda items mentioned
3. Any important context about the meeting purpose

Respond in JSON format:
{
    "type": "meeting_type",
    "topics": ["topic1", "topic2"],
    "context": "Brief description of meeting purpose"
}"""

        user = f"""Meeting Title: {meeting.title}

Meeting Description:
{meeting.description or "No description provided"}

Attendees: {len(meeting.attendees)} people
Meeting Time: {meeting.start_time.strftime("%A, %B %d at %I:%M %p")}"""

        response = self._call(system, user, max_tokens=512)

        # Parse JSON response
        try:
            # Handle potential markdown code blocks
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                response = response.split("```")[1].split("```")[0]

            data = json.loads(response.strip())
            return {
                "type": MeetingType(data.get("type", "unknown")),
                "topics": data.get("topics", []),
                "context": data.get("context", ""),
            }
        except (json.JSONDecodeError, ValueError):
            return {
                "type": MeetingType.UNKNOWN,
                "topics": [],
                "context": "",
            }

    async def synthesize_dossier(
        self,
        meeting: Meeting,
        people: list[PersonResearch],
        companies: list[CompanyResearch],
        meeting_type: MeetingType | None = None,
        topics: list[str] | None = None,
    ) -> tuple[list[str], list[str]]:
        """
        Generate talking points and risks/opportunities from research.

        Returns:
            Tuple of (talking_points, risks_and_opportunities)
        """
        system = """You are an expert at preparing professionals for meetings.
Given research about meeting attendees and their companies, generate:

1. 3-5 specific, actionable talking points tailored to this meeting
2. 2-4 risks or opportunities to be aware of

Be specific and actionable. Reference actual facts from the research.
Focus on things that would help build rapport or advance the meeting goals.

Respond in JSON format:
{
    "talking_points": [
        "Specific talking point 1",
        "Specific talking point 2"
    ],
    "risks_and_opportunities": [
        "⚠️ Risk: description",
        "✅ Opportunity: description"
    ]
}"""

        # Build research summary
        people_summary = []
        for person in people:
            summary = f"- {person.name or person.email}"
            if person.title:
                summary += f" ({person.title})"
            if person.company:
                summary += f" at {person.company}"
            if person.bio:
                summary += f"\n  Bio: {person.bio[:300]}"
            if person.recent_activity:
                summary += f"\n  Recent: {'; '.join(person.recent_activity[:2])}"
            people_summary.append(summary)

        companies_summary = []
        for company in companies:
            summary = f"- {company.name or company.domain}"
            if company.industry:
                summary += f" ({company.industry})"
            if company.description:
                summary += f"\n  About: {company.description[:300]}"
            if company.recent_news:
                summary += f"\n  News: {'; '.join(company.recent_news[:2])}"
            if company.key_facts:
                summary += f"\n  Facts: {'; '.join(company.key_facts[:2])}"
            companies_summary.append(summary)

        user = f"""Meeting: {meeting.title}
Time: {meeting.start_time.strftime("%A, %B %d at %I:%M %p")}
Type: {meeting_type.value if meeting_type else "unknown"}
Topics: {", ".join(topics) if topics else "not specified"}

PEOPLE:
{chr(10).join(people_summary) or "No research available"}

COMPANIES:
{chr(10).join(companies_summary) or "No research available"}

Generate talking points and risks/opportunities for this meeting."""

        response = self._call(system, user, max_tokens=1024)

        # Parse JSON response
        try:
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                response = response.split("```")[1].split("```")[0]

            data = json.loads(response.strip())
            return (
                data.get("talking_points", []),
                data.get("risks_and_opportunities", []),
            )
        except json.JSONDecodeError:
            # Fallback: return generic points
            return (
                ["Review attendee backgrounds before the call"],
                ["⚠️ Limited research available - consider manual lookup"],
            )

    async def generate_person_summary(
        self,
        person: PersonResearch,
    ) -> str:
        """Generate a concise, readable summary of a person."""
        if not person.bio and not person.recent_activity:
            return f"Limited information available for {person.name or person.email}"

        system = """You are an assistant that creates concise professional summaries.
Given research about a person, write a 2-3 sentence summary highlighting:
- Their current role and company
- One interesting or relevant fact
- Anything useful for building rapport

Be concise and professional. Do not make up information."""

        user = f"""Person: {person.name or person.email}
Title: {person.title or "Unknown"}
Company: {person.company or "Unknown"}

Bio/Background:
{person.bio or "Not available"}

Recent Activity:
{chr(10).join(person.recent_activity) if person.recent_activity else "Not available"}"""

        return self._call(system, user, max_tokens=256)

    async def generate_company_summary(
        self,
        company: CompanyResearch,
    ) -> str:
        """Generate a concise, readable summary of a company."""
        if not company.description and not company.recent_news:
            return f"Limited information available for {company.name or company.domain}"

        system = """You are an assistant that creates concise company summaries.
Given research about a company, write a 2-3 sentence summary highlighting:
- What the company does
- Recent news or developments
- Industry context

Be concise and factual. Do not make up information."""

        user = f"""Company: {company.name or company.domain}
Industry: {company.industry or "Unknown"}

Description:
{company.description or "Not available"}

Recent News:
{chr(10).join(company.recent_news) if company.recent_news else "Not available"}

Key Facts:
{chr(10).join(company.key_facts) if company.key_facts else "Not available"}"""

        return self._call(system, user, max_tokens=256)
