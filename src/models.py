"""Data models for the Meeting Prep Agent."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class MeetingType(str, Enum):
    """Types of meetings we can identify."""

    SALES_CALL = "sales_call"
    INTERVIEW = "interview"
    PARTNERSHIP = "partnership"
    INVESTOR = "investor"
    CUSTOMER_SUCCESS = "customer_success"
    VENDOR = "vendor"
    NETWORKING = "networking"
    UNKNOWN = "unknown"


class Attendee(BaseModel):
    """A meeting attendee."""

    email: str
    name: str | None = None
    is_organizer: bool = False
    is_self: bool = False

    @property
    def domain(self) -> str:
        """Extract domain from email."""
        return self.email.split("@")[1].lower()

    def is_external(self, user_domain: str) -> bool:
        """Check if attendee is external to user's organization."""
        return self.domain != user_domain.lower() and not self.is_self


class Company(BaseModel):
    """A company extracted from attendee domains."""

    domain: str
    name: str | None = None

    @classmethod
    def from_domain(cls, domain: str) -> "Company":
        """Create company from domain, inferring name."""
        # Simple heuristic: capitalize first part of domain
        name_part = domain.split(".")[0]
        name = name_part.replace("-", " ").replace("_", " ").title()
        return cls(domain=domain, name=name)


class Meeting(BaseModel):
    """A calendar meeting."""

    id: str
    title: str
    start_time: datetime
    end_time: datetime
    attendees: list[Attendee] = Field(default_factory=list)
    description: str | None = None
    location: str | None = None
    meet_link: str | None = None
    calendar_link: str | None = None

    def get_external_attendees(self, user_domain: str) -> list[Attendee]:
        """Get attendees external to user's organization."""
        return [a for a in self.attendees if a.is_external(user_domain)]

    def get_companies(self, user_domain: str) -> list[Company]:
        """Extract unique companies from external attendees."""
        domains = set()
        companies = []
        for attendee in self.get_external_attendees(user_domain):
            if attendee.domain not in domains:
                domains.add(attendee.domain)
                companies.append(Company.from_domain(attendee.domain))
        return companies


class PersonResearch(BaseModel):
    """Research results for a person."""

    email: str
    name: str | None = None
    title: str | None = None
    company: str | None = None
    bio: str | None = None
    recent_activity: list[str] = Field(default_factory=list)
    talking_points: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    raw_search_results: str | None = None


class CompanyResearch(BaseModel):
    """Research results for a company."""

    domain: str
    name: str | None = None
    description: str | None = None
    industry: str | None = None
    size: str | None = None
    recent_news: list[str] = Field(default_factory=list)
    key_facts: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    raw_search_results: str | None = None


class Dossier(BaseModel):
    """The final meeting prep dossier."""

    meeting: Meeting
    meeting_type: MeetingType = MeetingType.UNKNOWN
    meeting_context: str | None = None
    people: list[PersonResearch] = Field(default_factory=list)
    companies: list[CompanyResearch] = Field(default_factory=list)
    talking_points: list[str] = Field(default_factory=list)
    risks_and_opportunities: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    def to_email_subject(self) -> str:
        """Generate email subject line."""
        time_str = self.meeting.start_time.strftime("%I:%M %p")
        return f"📋 Prep for: {self.meeting.title} at {time_str}"


class ExtractedInfo(BaseModel):
    """Information extracted from a meeting (output of Node 1)."""

    attendees: list[Attendee]
    companies: list[Company]
    meeting_type: MeetingType = MeetingType.UNKNOWN
    topics: list[str] = Field(default_factory=list)
    context: str | None = None


class ResearchResults(BaseModel):
    """Combined research results (output of Node 2)."""

    people: list[PersonResearch] = Field(default_factory=list)
    companies: list[CompanyResearch] = Field(default_factory=list)


# Database models


class ProcessedMeetingRecord(BaseModel):
    """Record of a processed meeting in the database."""

    id: str | None = None
    meeting_id: str
    meeting_title: str | None = None
    meeting_time: datetime | None = None
    processed_at: datetime = Field(default_factory=datetime.utcnow)
    dossier_sent: bool = False
    dossier_content: dict | None = None
    error: str | None = None


class CachedPersonResearch(BaseModel):
    """Cached person research with expiration."""

    id: str | None = None
    email: str
    name: str | None = None
    research_data: PersonResearch
    researched_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime | None = None

    def is_expired(self) -> bool:
        """Check if cache entry has expired."""
        if not self.expires_at:
            return False
        return datetime.utcnow() > self.expires_at


class CachedCompanyResearch(BaseModel):
    """Cached company research with expiration."""

    id: str | None = None
    domain: str
    name: str | None = None
    research_data: CompanyResearch
    researched_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime | None = None

    def is_expired(self) -> bool:
        """Check if cache entry has expired."""
        if not self.expires_at:
            return False
        return datetime.utcnow() > self.expires_at
