# Deep Dive Meeting Prep Agent — Implementation Plan

## Overview

An agent that monitors your Google Calendar, identifies upcoming external meetings, researches attendees and their companies, and emails you a comprehensive "dossier" 15 minutes before each call.

**Stack**: Python, FastAPI, LangGraph, Modal, Supabase, Tavily, Resend, Streamlit

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                              MODAL (Scheduled)                                │
│  ┌─────────────┐                                                             │
│  │   Cron Job  │──── Every 5 min ────┐                                       │
│  │  (watcher)  │                     │                                       │
│  └─────────────┘                     ▼                                       │
│                            ┌─────────────────┐                               │
│                            │ Calendar Check  │                               │
│                            │ (Google API)    │                               │
│                            └────────┬────────┘                               │
│                                     │                                        │
│                    Meetings starting in 15-20 min?                           │
│                                     │                                        │
│                                     ▼                                        │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                         AGENT PIPELINE                                 │  │
│  │                                                                        │  │
│  │   ┌──────────┐     ┌──────────┐     ┌───────────┐     ┌──────────┐   │  │
│  │   │ Extractor│────▶│Researcher│────▶│Synthesizer│────▶│  Emailer │   │  │
│  │   │ (Node 1) │     │ (Node 2) │     │ (Node 3)  │     │ (Output) │   │  │
│  │   └──────────┘     └──────────┘     └───────────┘     └──────────┘   │  │
│  │                                                                        │  │
│  │   Available as: RAW Python  |  LangGraph                              │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                              SUPABASE                                         │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐              │
│  │ processed_mtgs  │  │  person_cache   │  │  user_settings  │              │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘              │
└──────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                           STREAMLIT UI                                        │
│  • View upcoming meetings          • Manual trigger research                 │
│  • Browse past dossiers            • Configure preferences                   │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
meeting-prep-agent/
├── src/
│   ├── __init__.py
│   ├── config.py                    # Environment config, settings
│   ├── models.py                    # Pydantic models for all data types
│   │
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── raw/
│   │   │   ├── __init__.py
│   │   │   ├── pipeline.py          # Main orchestrator (raw version)
│   │   │   ├── extractor.py         # Extract attendees from calendar event
│   │   │   ├── researcher.py        # Research people and companies
│   │   │   └── synthesizer.py       # Generate dossier with LLM
│   │   │
│   │   └── langgraph/
│   │       ├── __init__.py
│   │       ├── graph.py             # LangGraph workflow definition
│   │       ├── state.py             # Graph state schema
│   │       └── nodes.py             # Node implementations
│   │
│   ├── integrations/
│   │   ├── __init__.py
│   │   ├── google_calendar.py       # Google Calendar API client
│   │   ├── tavily_search.py         # Tavily research API
│   │   ├── resend_email.py          # Email sending via Resend
│   │   └── anthropic_llm.py         # Claude API wrapper
│   │
│   └── db/
│       ├── __init__.py
│       ├── client.py                # Supabase client setup
│       ├── repositories.py          # Data access layer
│       └── migrations.sql           # Database schema
│
├── modal_app.py                     # Modal deployment & scheduler
├── ui/
│   └── app.py                       # Streamlit dashboard
│
├── tests/
│   ├── __init__.py
│   ├── test_extractor.py
│   ├── test_researcher.py
│   ├── test_synthesizer.py
│   └── fixtures/                    # Sample calendar events, etc.
│
├── scripts/
│   ├── setup_google_oauth.py        # Helper to get Google credentials
│   └── test_pipeline.py             # Manual test script
│
├── .env.example
├── requirements.txt
├── pyproject.toml
└── README.md
```

---

## File-by-File Implementation Plan

### Phase 1: Foundation

#### 1.1 `requirements.txt`
```
# Core
python-dotenv>=1.0.0
pydantic>=2.0.0
pydantic-settings>=2.0.0

# LLM & Agents
anthropic>=0.40.0
langgraph>=0.2.0
langchain-anthropic>=0.2.0

# Integrations
google-auth>=2.0.0
google-auth-oauthlib>=1.0.0
google-api-python-client>=2.0.0
tavily-python>=0.3.0
resend>=2.0.0

# Database
supabase>=2.0.0

# Deployment
modal>=0.64.0

# UI
streamlit>=1.38.0

# Dev
pytest>=8.0.0
pytest-asyncio>=0.23.0
```

#### 1.2 `src/config.py`
- Load environment variables
- Define Settings class with all config
- Validate required keys on startup

```python
# Key settings:
# - GOOGLE_CREDENTIALS_JSON (OAuth credentials)
# - GOOGLE_TOKEN_JSON (stored OAuth token)
# - ANTHROPIC_API_KEY
# - TAVILY_API_KEY
# - RESEND_API_KEY
# - SUPABASE_URL
# - SUPABASE_KEY
# - USER_EMAIL (where to send dossiers)
# - PREP_MINUTES_BEFORE (default: 15)
```

#### 1.3 `src/models.py`
Define all data structures:

```python
class Attendee:
    email: str
    name: str | None
    is_organizer: bool
    is_external: bool  # Different domain than user

class Company:
    name: str
    domain: str

class Meeting:
    id: str
    title: str
    start_time: datetime
    end_time: datetime
    attendees: list[Attendee]
    companies: list[Company]
    description: str | None
    meet_link: str | None

class PersonResearch:
    email: str
    name: str | None
    title: str | None
    company: str | None
    bio: str | None
    recent_activity: list[str]
    sources: list[str]

class CompanyResearch:
    name: str
    domain: str
    description: str | None
    recent_news: list[str]
    key_facts: list[str]
    sources: list[str]

class Dossier:
    meeting: Meeting
    people: list[PersonResearch]
    companies: list[CompanyResearch]
    talking_points: list[str]
    risks_and_opportunities: list[str]
    generated_at: datetime

class ProcessedMeeting:
    meeting_id: str
    processed_at: datetime
    dossier_sent: bool
    error: str | None
```

#### 1.4 `src/db/migrations.sql`
```sql
-- Processed meetings (prevent duplicates)
CREATE TABLE processed_meetings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    meeting_id TEXT UNIQUE NOT NULL,
    meeting_title TEXT,
    meeting_time TIMESTAMPTZ,
    processed_at TIMESTAMPTZ DEFAULT NOW(),
    dossier_sent BOOLEAN DEFAULT FALSE,
    dossier_content JSONB,
    error TEXT
);

-- Person research cache
CREATE TABLE person_cache (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT UNIQUE NOT NULL,
    name TEXT,
    research_data JSONB,
    researched_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ DEFAULT (NOW() + INTERVAL '7 days')
);

-- Company research cache
CREATE TABLE company_cache (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    domain TEXT UNIQUE NOT NULL,
    name TEXT,
    research_data JSONB,
    researched_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ DEFAULT (NOW() + INTERVAL '1 day')
);

-- User settings
CREATE TABLE user_settings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_email TEXT UNIQUE NOT NULL,
    settings JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_processed_meetings_meeting_id ON processed_meetings(meeting_id);
CREATE INDEX idx_person_cache_email ON person_cache(email);
CREATE INDEX idx_company_cache_domain ON company_cache(domain);
CREATE INDEX idx_person_cache_expires ON person_cache(expires_at);
CREATE INDEX idx_company_cache_expires ON company_cache(expires_at);
```

#### 1.5 `src/db/client.py`
- Initialize Supabase client
- Connection pooling setup

#### 1.6 `src/db/repositories.py`
- `ProcessedMeetingRepo`: mark meetings processed, check if processed
- `PersonCacheRepo`: get/set person research with TTL
- `CompanyCacheRepo`: get/set company research with TTL
- `SettingsRepo`: get/update user settings

---

### Phase 2: Integrations

#### 2.1 `src/integrations/google_calendar.py`
```python
class GoogleCalendarClient:
    def __init__(self, credentials_json: str, token_json: str): ...

    async def get_upcoming_meetings(
        self,
        minutes_ahead: int = 20,
        minutes_behind: int = 15
    ) -> list[Meeting]:
        """Get meetings starting in the next 15-20 minutes."""
        ...

    async def get_meeting_by_id(self, meeting_id: str) -> Meeting | None:
        """Fetch specific meeting details."""
        ...

    def _parse_event(self, event: dict) -> Meeting:
        """Convert Google Calendar event to Meeting model."""
        ...

    def _extract_attendees(self, event: dict, user_domain: str) -> list[Attendee]:
        """Parse attendees, mark external ones."""
        ...
```

Key implementation notes:
- Use `google-auth-oauthlib` for OAuth flow
- Store refresh token to avoid re-auth
- Filter for meetings with external attendees only
- Handle recurring events properly

#### 2.2 `src/integrations/tavily_search.py`
```python
class TavilyResearcher:
    def __init__(self, api_key: str): ...

    async def research_person(
        self,
        email: str,
        name: str | None = None,
        company: str | None = None
    ) -> PersonResearch:
        """Research a person using Tavily search."""
        # Construct smart search queries:
        # - "{name} {company}"
        # - "{name} LinkedIn"
        # - "{email domain} {name}"
        ...

    async def research_company(
        self,
        domain: str,
        name: str | None = None
    ) -> CompanyResearch:
        """Research a company using Tavily search."""
        # Search queries:
        # - "{company name} news"
        # - "{company name} funding"
        # - "site:{domain}"
        ...

    async def research_batch(
        self,
        people: list[Attendee],
        companies: list[Company]
    ) -> tuple[list[PersonResearch], list[CompanyResearch]]:
        """Batch research with concurrency limits."""
        ...
```

Key implementation notes:
- Use `search_depth="advanced"` for better results
- Include `include_answer=True` for AI-summarized results
- Implement rate limiting (respect Tavily limits)
- Structure for easy extension to Proxycurl later

#### 2.3 `src/integrations/resend_email.py`
```python
class ResendEmailer:
    def __init__(self, api_key: str, from_email: str): ...

    async def send_dossier(
        self,
        to_email: str,
        dossier: Dossier
    ) -> bool:
        """Send formatted dossier email."""
        ...

    def _format_dossier_html(self, dossier: Dossier) -> str:
        """Convert dossier to beautiful HTML email."""
        ...

    def _format_dossier_text(self, dossier: Dossier) -> str:
        """Plain text fallback."""
        ...
```

Email template structure:
```
Subject: 📋 Prep for: {meeting_title} in 15 minutes

# Meeting: {title}
📅 {time} | 👥 {attendee_count} attendees

## People You're Meeting

### {Person Name} — {Title} at {Company}
{Bio summary}
**Recent Activity:**
- {activity 1}
- {activity 2}

## Companies

### {Company Name}
{Description}
**Recent News:**
- {news 1}
- {news 2}

## Suggested Talking Points
1. {point 1}
2. {point 2}
3. {point 3}

## Risks & Opportunities
⚠️ {risk}
✅ {opportunity}

---
Generated by Deep Dive Agent
```

#### 2.4 `src/integrations/anthropic_llm.py`
```python
class AnthropicLLM:
    def __init__(self, api_key: str, model: str = "claude-sonnet-4-20250514"): ...

    async def extract_meeting_context(
        self,
        meeting: Meeting
    ) -> dict:
        """Extract key context from meeting title/description."""
        # Identify: meeting type (sales, interview, partnership, etc.)
        # Extract: any mentioned topics, goals, or agenda items
        ...

    async def synthesize_dossier(
        self,
        meeting: Meeting,
        people: list[PersonResearch],
        companies: list[CompanyResearch]
    ) -> tuple[list[str], list[str]]:
        """Generate talking points and risks/opportunities."""
        ...
```

---

### Phase 3: Agent Implementation (RAW)

#### 3.1 `src/agent/raw/extractor.py`
```python
async def extract_meeting_info(
    meeting: Meeting,
    user_domain: str,
    llm: AnthropicLLM
) -> ExtractedInfo:
    """
    Node 1: Extract attendees and companies from meeting.

    - Filter to external attendees only
    - Extract company domains from emails
    - Use LLM to understand meeting context
    """
    external_attendees = [a for a in meeting.attendees if a.is_external]

    companies = {}
    for attendee in external_attendees:
        domain = attendee.email.split('@')[1]
        if domain not in companies:
            companies[domain] = Company(
                domain=domain,
                name=_domain_to_company_name(domain)
            )

    context = await llm.extract_meeting_context(meeting)

    return ExtractedInfo(
        attendees=external_attendees,
        companies=list(companies.values()),
        meeting_type=context.get('type'),
        topics=context.get('topics', [])
    )
```

#### 3.2 `src/agent/raw/researcher.py`
```python
async def research_meeting(
    extracted: ExtractedInfo,
    tavily: TavilyResearcher,
    person_cache: PersonCacheRepo,
    company_cache: CompanyCacheRepo
) -> ResearchResults:
    """
    Node 2: Research all people and companies.

    - Check cache first
    - Batch concurrent requests
    - Store results in cache
    """
    people_research = []
    companies_research = []

    # Research people (with cache check)
    for attendee in extracted.attendees:
        cached = await person_cache.get(attendee.email)
        if cached and not cached.is_expired:
            people_research.append(cached.data)
        else:
            research = await tavily.research_person(
                email=attendee.email,
                name=attendee.name,
                company=_get_company_for_attendee(attendee, extracted.companies)
            )
            await person_cache.set(attendee.email, research)
            people_research.append(research)

    # Research companies (with cache check)
    for company in extracted.companies:
        cached = await company_cache.get(company.domain)
        if cached and not cached.is_expired:
            companies_research.append(cached.data)
        else:
            research = await tavily.research_company(
                domain=company.domain,
                name=company.name
            )
            await company_cache.set(company.domain, research)
            companies_research.append(research)

    return ResearchResults(
        people=people_research,
        companies=companies_research
    )
```

#### 3.3 `src/agent/raw/synthesizer.py`
```python
async def synthesize_dossier(
    meeting: Meeting,
    extracted: ExtractedInfo,
    research: ResearchResults,
    llm: AnthropicLLM
) -> Dossier:
    """
    Node 3: Generate final dossier with LLM.

    - Combine all research
    - Generate talking points
    - Identify risks and opportunities
    """
    talking_points, risks_opps = await llm.synthesize_dossier(
        meeting=meeting,
        people=research.people,
        companies=research.companies,
        meeting_type=extracted.meeting_type,
        topics=extracted.topics
    )

    return Dossier(
        meeting=meeting,
        people=research.people,
        companies=research.companies,
        talking_points=talking_points,
        risks_and_opportunities=risks_opps,
        generated_at=datetime.utcnow()
    )
```

#### 3.4 `src/agent/raw/pipeline.py`
```python
class RawPipeline:
    """Raw implementation of the meeting prep agent."""

    def __init__(
        self,
        calendar: GoogleCalendarClient,
        tavily: TavilyResearcher,
        llm: AnthropicLLM,
        emailer: ResendEmailer,
        db: DatabaseClient,
        user_email: str,
        user_domain: str
    ): ...

    async def process_meeting(self, meeting: Meeting) -> Dossier:
        """Run full pipeline for a single meeting."""
        # Node 1: Extract
        extracted = await extract_meeting_info(
            meeting, self.user_domain, self.llm
        )

        # Node 2: Research
        research = await research_meeting(
            extracted,
            self.tavily,
            self.db.person_cache,
            self.db.company_cache
        )

        # Node 3: Synthesize
        dossier = await synthesize_dossier(
            meeting, extracted, research, self.llm
        )

        return dossier

    async def run(self) -> list[Dossier]:
        """Main entry point: check calendar and process meetings."""
        # Get upcoming meetings
        meetings = await self.calendar.get_upcoming_meetings(
            minutes_ahead=20,
            minutes_behind=15
        )

        results = []
        for meeting in meetings:
            # Skip if already processed
            if await self.db.processed_meetings.is_processed(meeting.id):
                continue

            # Skip if no external attendees
            if not any(a.is_external for a in meeting.attendees):
                continue

            try:
                # Process and send
                dossier = await self.process_meeting(meeting)
                await self.emailer.send_dossier(self.user_email, dossier)

                # Mark as processed
                await self.db.processed_meetings.mark_processed(
                    meeting.id, dossier, success=True
                )
                results.append(dossier)

            except Exception as e:
                await self.db.processed_meetings.mark_processed(
                    meeting.id, None, success=False, error=str(e)
                )
                raise

        return results
```

---

### Phase 4: Agent Implementation (LangGraph)

#### 4.1 `src/agent/langgraph/state.py`
```python
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    """State that flows through the graph."""
    # Input
    meeting: Meeting
    user_domain: str

    # After extraction
    external_attendees: list[Attendee]
    companies: list[Company]
    meeting_type: str | None
    topics: list[str]

    # After research
    people_research: list[PersonResearch]
    company_research: list[CompanyResearch]

    # After synthesis
    dossier: Dossier | None

    # Metadata
    errors: list[str]
```

#### 4.2 `src/agent/langgraph/nodes.py`
```python
async def extractor_node(state: AgentState, config: dict) -> dict:
    """Node 1: Extract attendees and companies."""
    llm = config["configurable"]["llm"]
    meeting = state["meeting"]
    user_domain = state["user_domain"]

    external = [a for a in meeting.attendees if a.is_external]

    companies = {}
    for attendee in external:
        domain = attendee.email.split('@')[1]
        if domain not in companies:
            companies[domain] = Company(domain=domain, name=_infer_name(domain))

    context = await llm.extract_meeting_context(meeting)

    return {
        "external_attendees": external,
        "companies": list(companies.values()),
        "meeting_type": context.get("type"),
        "topics": context.get("topics", [])
    }


async def researcher_node(state: AgentState, config: dict) -> dict:
    """Node 2: Research people and companies."""
    tavily = config["configurable"]["tavily"]
    person_cache = config["configurable"]["person_cache"]
    company_cache = config["configurable"]["company_cache"]

    people_research = []
    for attendee in state["external_attendees"]:
        cached = await person_cache.get(attendee.email)
        if cached:
            people_research.append(cached)
        else:
            research = await tavily.research_person(
                email=attendee.email,
                name=attendee.name
            )
            await person_cache.set(attendee.email, research)
            people_research.append(research)

    company_research = []
    for company in state["companies"]:
        cached = await company_cache.get(company.domain)
        if cached:
            company_research.append(cached)
        else:
            research = await tavily.research_company(company.domain, company.name)
            await company_cache.set(company.domain, research)
            company_research.append(research)

    return {
        "people_research": people_research,
        "company_research": company_research
    }


async def synthesizer_node(state: AgentState, config: dict) -> dict:
    """Node 3: Generate dossier."""
    llm = config["configurable"]["llm"]

    talking_points, risks_opps = await llm.synthesize_dossier(
        meeting=state["meeting"],
        people=state["people_research"],
        companies=state["company_research"]
    )

    dossier = Dossier(
        meeting=state["meeting"],
        people=state["people_research"],
        companies=state["company_research"],
        talking_points=talking_points,
        risks_and_opportunities=risks_opps,
        generated_at=datetime.utcnow()
    )

    return {"dossier": dossier}
```

#### 4.3 `src/agent/langgraph/graph.py`
```python
from langgraph.graph import StateGraph, END

def create_meeting_prep_graph() -> StateGraph:
    """Build the LangGraph workflow."""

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

    # Compile
    return workflow.compile()


class LangGraphPipeline:
    """LangGraph implementation of the meeting prep agent."""

    def __init__(
        self,
        calendar: GoogleCalendarClient,
        tavily: TavilyResearcher,
        llm: AnthropicLLM,
        emailer: ResendEmailer,
        db: DatabaseClient,
        user_email: str,
        user_domain: str
    ):
        self.calendar = calendar
        self.emailer = emailer
        self.db = db
        self.user_email = user_email
        self.user_domain = user_domain

        # Build graph
        self.graph = create_meeting_prep_graph()

        # Config passed to nodes
        self.config = {
            "configurable": {
                "llm": llm,
                "tavily": tavily,
                "person_cache": db.person_cache,
                "company_cache": db.company_cache
            }
        }

    async def process_meeting(self, meeting: Meeting) -> Dossier:
        """Run graph for a single meeting."""
        initial_state = {
            "meeting": meeting,
            "user_domain": self.user_domain,
            "external_attendees": [],
            "companies": [],
            "meeting_type": None,
            "topics": [],
            "people_research": [],
            "company_research": [],
            "dossier": None,
            "errors": []
        }

        result = await self.graph.ainvoke(initial_state, self.config)
        return result["dossier"]

    async def run(self) -> list[Dossier]:
        """Main entry point."""
        meetings = await self.calendar.get_upcoming_meetings(
            minutes_ahead=20,
            minutes_behind=15
        )

        results = []
        for meeting in meetings:
            if await self.db.processed_meetings.is_processed(meeting.id):
                continue

            if not any(a.is_external for a in meeting.attendees):
                continue

            try:
                dossier = await self.process_meeting(meeting)
                await self.emailer.send_dossier(self.user_email, dossier)
                await self.db.processed_meetings.mark_processed(
                    meeting.id, dossier, success=True
                )
                results.append(dossier)
            except Exception as e:
                await self.db.processed_meetings.mark_processed(
                    meeting.id, None, success=False, error=str(e)
                )
                raise

        return results
```

---

### Phase 5: Modal Deployment

#### 5.1 `modal_app.py`
```python
import modal

app = modal.App("meeting-prep-agent")

# Define image with dependencies
image = modal.Image.debian_slim(python_version="3.11").pip_install_from_requirements(
    "requirements.txt"
)

# Secrets from Modal dashboard
secrets = [
    modal.Secret.from_name("google-calendar-credentials"),
    modal.Secret.from_name("anthropic-api-key"),
    modal.Secret.from_name("tavily-api-key"),
    modal.Secret.from_name("resend-api-key"),
    modal.Secret.from_name("supabase-credentials"),
]


@app.function(
    image=image,
    secrets=secrets,
    schedule=modal.Cron("*/5 * * * *"),  # Every 5 minutes
    timeout=300,  # 5 minute timeout
)
async def scheduled_check():
    """Scheduled function that checks calendar and processes meetings."""
    from src.config import Settings
    from src.agent.langgraph.graph import LangGraphPipeline
    # ... or from src.agent.raw.pipeline import RawPipeline

    settings = Settings()
    pipeline = LangGraphPipeline.from_settings(settings)

    dossiers = await pipeline.run()

    return {
        "processed": len(dossiers),
        "meetings": [d.meeting.title for d in dossiers]
    }


@app.function(image=image, secrets=secrets)
async def process_single_meeting(meeting_id: str):
    """Manually trigger processing for a specific meeting."""
    from src.config import Settings
    from src.agent.langgraph.graph import LangGraphPipeline

    settings = Settings()
    pipeline = LangGraphPipeline.from_settings(settings)

    meeting = await pipeline.calendar.get_meeting_by_id(meeting_id)
    if not meeting:
        return {"error": "Meeting not found"}

    dossier = await pipeline.process_meeting(meeting)
    await pipeline.emailer.send_dossier(settings.user_email, dossier)

    return {"success": True, "meeting": meeting.title}


@app.local_entrypoint()
def main(meeting_id: str = None):
    """CLI entrypoint for testing."""
    if meeting_id:
        result = process_single_meeting.remote(meeting_id)
    else:
        result = scheduled_check.remote()
    print(result)
```

---

### Phase 6: Streamlit UI

#### 6.1 `ui/app.py`
```python
import streamlit as st
from datetime import datetime, timedelta

st.set_page_config(
    page_title="Meeting Prep Agent",
    page_icon="📋",
    layout="wide"
)

# Initialize clients
@st.cache_resource
def get_clients():
    from src.config import Settings
    from src.db.client import DatabaseClient
    from src.integrations.google_calendar import GoogleCalendarClient

    settings = Settings()
    return {
        "db": DatabaseClient(settings),
        "calendar": GoogleCalendarClient(settings)
    }

clients = get_clients()

# Sidebar
st.sidebar.title("📋 Meeting Prep Agent")
page = st.sidebar.radio(
    "Navigation",
    ["Upcoming Meetings", "Past Dossiers", "Manual Research", "Settings"]
)

# Page: Upcoming Meetings
if page == "Upcoming Meetings":
    st.header("Upcoming Meetings")

    meetings = clients["calendar"].get_upcoming_meetings(minutes_ahead=1440)  # Next 24h

    for meeting in meetings:
        with st.expander(f"📅 {meeting.title} — {meeting.start_time.strftime('%I:%M %p')}"):
            st.write(f"**Attendees:** {len(meeting.attendees)}")

            external = [a for a in meeting.attendees if a.is_external]
            if external:
                st.write("**External:**")
                for a in external:
                    st.write(f"  - {a.name or a.email}")

            col1, col2 = st.columns(2)
            with col1:
                if st.button(f"🔬 Research Now", key=f"research_{meeting.id}"):
                    with st.spinner("Researching..."):
                        # Trigger Modal function
                        import modal
                        process_single_meeting = modal.Function.lookup(
                            "meeting-prep-agent", "process_single_meeting"
                        )
                        result = process_single_meeting.remote(meeting.id)
                        st.success(f"Dossier sent! {result}")

            with col2:
                processed = clients["db"].processed_meetings.get(meeting.id)
                if processed:
                    st.info("✅ Already processed")

# Page: Past Dossiers
elif page == "Past Dossiers":
    st.header("Past Dossiers")

    dossiers = clients["db"].processed_meetings.get_recent(limit=20)

    for record in dossiers:
        with st.expander(f"📋 {record.meeting_title} — {record.processed_at.strftime('%Y-%m-%d %H:%M')}"):
            if record.dossier_content:
                dossier = record.dossier_content

                st.subheader("People")
                for person in dossier.get("people", []):
                    st.write(f"**{person.get('name', 'Unknown')}** — {person.get('title', '')}")
                    st.write(person.get("bio", ""))

                st.subheader("Talking Points")
                for point in dossier.get("talking_points", []):
                    st.write(f"- {point}")

            if record.error:
                st.error(f"Error: {record.error}")

# Page: Manual Research
elif page == "Manual Research":
    st.header("Manual Research")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Research Person")
        email = st.text_input("Email")
        name = st.text_input("Name (optional)")
        company = st.text_input("Company (optional)")

        if st.button("Research Person"):
            with st.spinner("Researching..."):
                from src.integrations.tavily_search import TavilyResearcher
                from src.config import Settings

                settings = Settings()
                tavily = TavilyResearcher(settings.tavily_api_key)
                result = tavily.research_person(email, name, company)

                st.json(result.model_dump())

    with col2:
        st.subheader("Research Company")
        domain = st.text_input("Domain (e.g., acme.com)")
        company_name = st.text_input("Company Name (optional)")

        if st.button("Research Company"):
            with st.spinner("Researching..."):
                from src.integrations.tavily_search import TavilyResearcher
                from src.config import Settings

                settings = Settings()
                tavily = TavilyResearcher(settings.tavily_api_key)
                result = tavily.research_company(domain, company_name)

                st.json(result.model_dump())

# Page: Settings
elif page == "Settings":
    st.header("Settings")

    settings = clients["db"].settings.get(st.session_state.get("user_email", "default"))

    prep_minutes = st.slider(
        "Send dossier X minutes before meeting",
        min_value=5,
        max_value=60,
        value=settings.get("prep_minutes", 15)
    )

    research_depth = st.selectbox(
        "Research depth",
        ["basic", "standard", "thorough"],
        index=1
    )

    include_company_news = st.checkbox(
        "Include recent company news",
        value=settings.get("include_company_news", True)
    )

    if st.button("Save Settings"):
        clients["db"].settings.update({
            "prep_minutes": prep_minutes,
            "research_depth": research_depth,
            "include_company_news": include_company_news
        })
        st.success("Settings saved!")
```

---

## Implementation Order

### Week 1: Foundation
1. ✅ Set up project structure
2. ✅ `config.py` and `models.py`
3. ✅ Database schema and `repositories.py`
4. ✅ Google Calendar integration
5. ✅ Basic tests with fixtures

### Week 2: Core Agent
6. ✅ Tavily integration
7. ✅ Anthropic LLM integration
8. ✅ Raw pipeline implementation
9. ✅ LangGraph pipeline implementation
10. ✅ Resend email integration

### Week 3: Deployment & UI
11. ✅ Modal deployment
12. ✅ Streamlit UI
13. ✅ End-to-end testing
14. ✅ Documentation

---

## Extension Points (Future)

### Adding LinkedIn (Proxycurl)
```python
# src/integrations/proxycurl.py
class ProxycurlClient:
    async def get_linkedin_profile(self, linkedin_url: str) -> LinkedInProfile: ...

# In researcher.py, add:
if settings.use_proxycurl and linkedin_url:
    linkedin_data = await proxycurl.get_linkedin_profile(linkedin_url)
    person_research.linkedin = linkedin_data
```

### Adding More Research Sources
```python
# src/integrations/base.py
class ResearchProvider(Protocol):
    async def research_person(self, email: str, name: str | None) -> PersonResearch: ...
    async def research_company(self, domain: str) -> CompanyResearch: ...

# Implement for: Apollo, Clearbit, Hunter.io, etc.
```

### Multi-User Support
- Add Auth0/Clerk integration
- Per-user Google OAuth tokens stored in Supabase
- User-scoped database queries
- Subscription/billing with Stripe

---

## Environment Variables

```bash
# .env.example

# Google Calendar
GOOGLE_CREDENTIALS_JSON='{...}'  # OAuth client credentials
GOOGLE_TOKEN_JSON='{...}'        # Stored OAuth token (after first auth)

# LLM
ANTHROPIC_API_KEY=sk-ant-...

# Research
TAVILY_API_KEY=tvly-...
# PROXYCURL_API_KEY=...  # Optional, for LinkedIn

# Email
RESEND_API_KEY=re_...
FROM_EMAIL=dossiers@yourdomain.com

# Database
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_KEY=eyJ...

# User Config
USER_EMAIL=you@yourdomain.com
USER_DOMAIN=yourdomain.com
PREP_MINUTES_BEFORE=15
```

---

## Testing Strategy

### Unit Tests
- `test_extractor.py`: Mock calendar events, verify attendee extraction
- `test_researcher.py`: Mock Tavily responses, verify caching logic
- `test_synthesizer.py`: Mock LLM responses, verify dossier structure

### Integration Tests
- `test_pipeline.py`: Full pipeline with mocked external services
- `test_calendar.py`: Real Google Calendar API (with test calendar)
- `test_email.py`: Real Resend API (with test email)

### Fixtures
```python
# tests/fixtures/calendar_events.py
SAMPLE_SALES_CALL = {
    "id": "abc123",
    "summary": "Sales Call - Acme Corp",
    "start": {"dateTime": "2024-01-15T10:00:00-08:00"},
    "attendees": [
        {"email": "you@yourcompany.com", "self": True},
        {"email": "jane.doe@acme.com", "displayName": "Jane Doe"},
        {"email": "john.smith@acme.com", "displayName": "John Smith"}
    ]
}
```

---

## Cost Estimates

| Service | Free Tier | Estimated Monthly Cost |
|---------|-----------|----------------------|
| Supabase | 500MB DB, 1GB storage | $0 (free tier) |
| Modal | $30 free credits | $5-10 |
| Anthropic | — | $10-30 (depends on usage) |
| Tavily | 1000 searches/month | $0 (free tier) |
| Resend | 3000 emails/month | $0 (free tier) |

**Total**: ~$15-40/month for moderate usage

---

## Ready to Build?

This plan provides:
1. Complete project structure
2. All data models defined
3. Both raw and LangGraph implementations
4. Full deployment configuration
5. Admin UI with Streamlit
6. Clear extension points for LinkedIn/other sources

Let me know when you want to start implementation. I recommend beginning with Phase 1 (foundation) and the Google Calendar integration, as that's the critical data source everything depends on.
