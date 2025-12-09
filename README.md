# Deep Dive Meeting Prep Agent

An AI agent that monitors your Google Calendar, researches attendees before external meetings, and emails you a comprehensive prep dossier 15 minutes before each call.

## Features

- **Automatic Calendar Monitoring**: Checks your calendar every 5 minutes for upcoming external meetings
- **Intelligent Research**: Uses Tavily AI search to research attendees and their companies
- **Smart Synthesis**: Claude generates tailored talking points and identifies risks/opportunities
- **Beautiful Dossiers**: Sends formatted HTML emails with all the prep you need
- **Caching**: Avoids redundant research with intelligent caching (7 days for people, 1 day for companies)
- **Two Implementations**: Both raw Python and LangGraph versions for learning

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Calendar   │────▶│  Extractor  │────▶│ Researcher  │────▶│ Synthesizer │
│   Watcher   │     │   (Node 1)  │     │  (Node 2)   │     │  (Node 3)   │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
                                                                   │
                                                                   ▼
                                                            ┌─────────────┐
                                                            │   Emailer   │
                                                            └─────────────┘
```

## Tech Stack

- **Python 3.11+**
- **LangGraph** - Workflow orchestration
- **Anthropic Claude** - LLM for synthesis
- **Tavily** - AI-optimized web search
- **Google Calendar API** - Calendar integration
- **Resend** - Email delivery
- **Supabase** - Database (PostgreSQL)
- **Modal** - Serverless deployment
- **Streamlit** - Admin dashboard

## Quick Start

### 1. Clone and Install

```bash
cd meeting-prep-agent
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows
pip install -r requirements.txt
```

### 2. Set Up Services

You'll need accounts with:
- [Google Cloud Console](https://console.cloud.google.com/) - Calendar API
- [Anthropic](https://console.anthropic.com/) - Claude API
- [Tavily](https://tavily.com/) - Search API
- [Resend](https://resend.com/) - Email API
- [Supabase](https://supabase.com/) - Database

### 3. Configure Environment

```bash
cp .env.example .env
# Edit .env with your API keys
```

### 4. Set Up Google OAuth

```bash
python scripts/setup_google_oauth.py
```

### 5. Create Database Tables

Run the SQL in `src/db/migrations.sql` in your Supabase SQL editor.

### 6. Test Locally

```bash
# List upcoming meetings
python scripts/test_pipeline.py

# Research next external meeting
python scripts/test_pipeline.py --research

# Use LangGraph pipeline
python scripts/test_pipeline.py --research --langgraph
```

### 7. Run Streamlit Dashboard

```bash
streamlit run ui/app.py
```

### 8. Deploy to Modal

```bash
# Set up Modal secrets (see modal_app.py for secret names)
modal secret create google-calendar-credentials ...
modal secret create anthropic-api-key ANTHROPIC_API_KEY=sk-ant-...
# ... etc

# Deploy
modal deploy modal_app.py
```

## Project Structure

```
meeting-prep-agent/
├── src/
│   ├── config.py              # Settings management
│   ├── models.py              # Pydantic data models
│   ├── agent/
│   │   ├── raw/               # Raw Python implementation
│   │   │   ├── pipeline.py    # Main orchestrator
│   │   │   ├── extractor.py   # Node 1: Extract attendees
│   │   │   ├── researcher.py  # Node 2: Research
│   │   │   └── synthesizer.py # Node 3: Generate dossier
│   │   └── langgraph/         # LangGraph implementation
│   │       ├── graph.py       # Workflow definition
│   │       ├── state.py       # State schema
│   │       └── nodes.py       # Node implementations
│   ├── integrations/
│   │   ├── google_calendar.py # Calendar API client
│   │   ├── tavily_search.py   # Research API
│   │   ├── anthropic_llm.py   # Claude wrapper
│   │   └── resend_email.py    # Email sending
│   └── db/
│       ├── client.py          # Supabase client
│       ├── repositories.py    # Data access layer
│       └── migrations.sql     # Database schema
├── modal_app.py               # Modal deployment
├── ui/app.py                  # Streamlit dashboard
├── scripts/
│   ├── setup_google_oauth.py  # OAuth helper
│   └── test_pipeline.py       # Testing script
└── tests/                     # Unit tests
```

## Raw vs LangGraph Implementations

### Raw Pipeline (`src/agent/raw/`)
- Direct function calls
- Explicit control flow
- ~150 lines of core logic
- Best for understanding the flow

### LangGraph Pipeline (`src/agent/langgraph/`)
- Graph-based workflow
- Typed state management
- Built-in visualization
- Easier to extend with conditional edges

Both produce identical output - choose based on your needs.

## Extending

### Adding LinkedIn Research (Proxycurl)

The `ResearchProvider` protocol in `tavily_search.py` makes it easy to add new sources:

```python
# src/integrations/proxycurl.py
class ProxycurlClient(ResearchProvider):
    async def research_person(self, email, name, company):
        # Call Proxycurl API
        ...
```

### Adding New Research Sources

Implement the `ResearchProvider` protocol:

```python
class ResearchProvider(Protocol):
    async def research_person(self, email, name, company) -> PersonResearch: ...
    async def research_company(self, domain, name) -> CompanyResearch: ...
```

## Cost Estimates

| Service | Free Tier | Estimated Monthly |
|---------|-----------|------------------|
| Supabase | 500MB DB | $0 |
| Modal | $30 credits | $5-10 |
| Anthropic | — | $10-30 |
| Tavily | 1000 searches | $0 |
| Resend | 3000 emails | $0 |

**Total**: ~$15-40/month for moderate usage

## License

MIT
