"""Streamlit dashboard for the Meeting Prep Agent."""

import asyncio
import json
from datetime import datetime, timedelta

import streamlit as st

st.set_page_config(
    page_title="Meeting Prep Agent",
    page_icon="📋",
    layout="wide",
)

# Initialize session state
if "settings_loaded" not in st.session_state:
    st.session_state.settings_loaded = False
    st.session_state.settings = None
    st.session_state.db = None
    st.session_state.calendar = None


def load_clients():
    """Load settings and initialize clients."""
    if st.session_state.settings_loaded:
        return True

    try:
        from src.config import get_settings
        from src.db.client import DatabaseClient
        from src.integrations.google_calendar import GoogleCalendarClient

        settings = get_settings()
        st.session_state.settings = settings
        st.session_state.db = DatabaseClient(settings)
        st.session_state.calendar = GoogleCalendarClient.from_settings(settings)
        st.session_state.settings_loaded = True
        return True
    except Exception as e:
        st.error(f"Failed to load settings: {e}")
        st.info("Make sure you have a .env file configured. See .env.example")
        return False


def run_async(coro):
    """Run an async function synchronously."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# Sidebar navigation
st.sidebar.title("📋 Meeting Prep Agent")
st.sidebar.markdown("---")

page = st.sidebar.radio(
    "Navigation",
    ["Dashboard", "Upcoming Meetings", "Past Dossiers", "Manual Research", "Settings"],
    label_visibility="collapsed",
)

st.sidebar.markdown("---")
st.sidebar.markdown(
    """
    **Quick Actions**
    """
)

if st.sidebar.button("🔄 Refresh Data"):
    st.session_state.settings_loaded = False
    st.rerun()


# Dashboard Page
if page == "Dashboard":
    st.title("📋 Meeting Prep Agent Dashboard")

    if not load_clients():
        st.stop()

    col1, col2, col3 = st.columns(3)

    # Get stats
    try:
        recent_dossiers = st.session_state.db.processed_meetings.get_recent(limit=100)
        successful = sum(1 for d in recent_dossiers if d.dossier_sent)
        failed = sum(1 for d in recent_dossiers if d.error)

        with col1:
            st.metric("Dossiers Sent (Last 100)", successful)

        with col2:
            st.metric("Failed", failed)

        with col3:
            # Get upcoming external meetings
            meetings = st.session_state.calendar.get_upcoming_meetings(
                minutes_ahead=60 * 24,  # Next 24 hours
                minutes_behind=0,
            )
            external_count = sum(
                1 for m in meetings
                if m.get_external_attendees(st.session_state.settings.user_domain)
            )
            st.metric("Upcoming External Meetings (24h)", external_count)

    except Exception as e:
        st.error(f"Failed to load stats: {e}")

    st.markdown("---")

    # Recent activity
    st.subheader("Recent Activity")

    try:
        recent = st.session_state.db.processed_meetings.get_recent(limit=10)

        if not recent:
            st.info("No meetings processed yet.")
        else:
            for record in recent:
                status = "✅" if record.dossier_sent else "❌"
                time_str = record.processed_at.strftime("%Y-%m-%d %H:%M") if record.processed_at else "Unknown"

                with st.expander(f"{status} {record.meeting_title or 'Unknown Meeting'} — {time_str}"):
                    if record.error:
                        st.error(f"Error: {record.error}")

                    if record.dossier_content:
                        st.json(record.dossier_content)

    except Exception as e:
        st.error(f"Failed to load recent activity: {e}")


# Upcoming Meetings Page
elif page == "Upcoming Meetings":
    st.title("📅 Upcoming Meetings")

    if not load_clients():
        st.stop()

    hours_ahead = st.slider("Hours ahead", 1, 72, 24)

    try:
        meetings = st.session_state.calendar.get_upcoming_meetings(
            minutes_ahead=hours_ahead * 60,
            minutes_behind=0,
        )

        if not meetings:
            st.info("No upcoming meetings found.")
        else:
            for meeting in meetings:
                external = meeting.get_external_attendees(st.session_state.settings.user_domain)
                external_badge = f"👥 {len(external)} external" if external else "🏠 Internal only"

                time_str = meeting.start_time.strftime("%a %b %d, %I:%M %p")

                with st.expander(f"📅 {meeting.title} — {time_str} {external_badge}"):
                    col1, col2 = st.columns([2, 1])

                    with col1:
                        st.write(f"**Time:** {time_str}")
                        st.write(f"**Duration:** {(meeting.end_time - meeting.start_time).seconds // 60} minutes")

                        if meeting.location:
                            st.write(f"**Location:** {meeting.location}")

                        if meeting.meet_link:
                            st.write(f"**Meet Link:** [{meeting.meet_link}]({meeting.meet_link})")

                        if meeting.description:
                            st.write("**Description:**")
                            st.write(meeting.description[:500])

                    with col2:
                        st.write("**Attendees:**")
                        for attendee in meeting.attendees:
                            if attendee.is_self:
                                continue
                            badge = "🔵" if attendee.is_external(st.session_state.settings.user_domain) else "⚪"
                            name = attendee.name or attendee.email
                            st.write(f"{badge} {name}")

                    st.markdown("---")

                    # Check if already processed
                    processed = st.session_state.db.processed_meetings.get(meeting.id)

                    if processed and processed.dossier_sent:
                        st.success("✅ Dossier already sent")
                        if st.button("View Dossier", key=f"view_{meeting.id}"):
                            st.json(processed.dossier_content)
                    elif external:
                        if st.button("🔬 Research Now", key=f"research_{meeting.id}"):
                            with st.spinner("Researching attendees and generating dossier..."):
                                try:
                                    from src.agent.langgraph.graph import LangGraphPipeline

                                    pipeline = LangGraphPipeline.from_settings(st.session_state.settings)
                                    dossier = run_async(pipeline.process_meeting(meeting))

                                    # Show results
                                    st.success("Research complete!")

                                    st.subheader("Talking Points")
                                    for point in dossier.talking_points:
                                        st.write(f"• {point}")

                                    st.subheader("Risks & Opportunities")
                                    for item in dossier.risks_and_opportunities:
                                        st.write(f"• {item}")

                                    # Option to send email
                                    if st.button("📧 Send Email", key=f"send_{meeting.id}"):
                                        from src.integrations.resend_email import ResendEmailer

                                        emailer = ResendEmailer(
                                            api_key=st.session_state.settings.resend_api_key,
                                            from_email=st.session_state.settings.from_email,
                                        )
                                        emailer.send_dossier(
                                            st.session_state.settings.user_email,
                                            dossier,
                                        )
                                        st.success(f"Email sent to {st.session_state.settings.user_email}")

                                except Exception as e:
                                    st.error(f"Research failed: {e}")
                    else:
                        st.info("No external attendees - no research needed")

    except Exception as e:
        st.error(f"Failed to load meetings: {e}")


# Past Dossiers Page
elif page == "Past Dossiers":
    st.title("📚 Past Dossiers")

    if not load_clients():
        st.stop()

    try:
        dossiers = st.session_state.db.processed_meetings.get_recent(limit=50)

        if not dossiers:
            st.info("No dossiers generated yet.")
        else:
            # Filter to successful only
            successful_dossiers = [d for d in dossiers if d.dossier_sent and d.dossier_content]

            if not successful_dossiers:
                st.info("No successful dossiers yet.")
            else:
                for record in successful_dossiers:
                    time_str = record.processed_at.strftime("%Y-%m-%d %H:%M") if record.processed_at else "Unknown"

                    with st.expander(f"📋 {record.meeting_title or 'Unknown'} — {time_str}"):
                        dossier = record.dossier_content

                        if dossier:
                            # Talking points
                            if dossier.get("talking_points"):
                                st.subheader("Talking Points")
                                for point in dossier["talking_points"]:
                                    st.write(f"• {point}")

                            # Risks
                            if dossier.get("risks_and_opportunities"):
                                st.subheader("Risks & Opportunities")
                                for item in dossier["risks_and_opportunities"]:
                                    st.write(f"• {item}")

                            # People
                            if dossier.get("people"):
                                st.subheader("People Researched")
                                for person in dossier["people"]:
                                    name = person.get("name") or person.get("email", "Unknown")
                                    title = person.get("title", "")
                                    company = person.get("company", "")
                                    st.write(f"**{name}** — {title} at {company}")
                                    if person.get("bio"):
                                        st.write(person["bio"][:300])

                            # Companies
                            if dossier.get("companies"):
                                st.subheader("Companies Researched")
                                for company in dossier["companies"]:
                                    name = company.get("name") or company.get("domain", "Unknown")
                                    st.write(f"**{name}**")
                                    if company.get("description"):
                                        st.write(company["description"][:300])

                            # Raw JSON
                            with st.expander("View Raw JSON"):
                                st.json(dossier)

    except Exception as e:
        st.error(f"Failed to load dossiers: {e}")


# Manual Research Page
elif page == "Manual Research":
    st.title("🔬 Manual Research")

    if not load_clients():
        st.stop()

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Research Person")

        person_email = st.text_input("Email", key="person_email")
        person_name = st.text_input("Name (optional)", key="person_name")
        person_company = st.text_input("Company (optional)", key="person_company")

        if st.button("Research Person", disabled=not person_email):
            with st.spinner("Researching..."):
                try:
                    from src.integrations.tavily_search import TavilyResearcher

                    tavily = TavilyResearcher(st.session_state.settings.tavily_api_key)
                    result = run_async(
                        tavily.research_person(
                            email=person_email,
                            name=person_name or None,
                            company=person_company or None,
                        )
                    )

                    st.success("Research complete!")

                    st.write(f"**Name:** {result.name or 'Unknown'}")
                    st.write(f"**Title:** {result.title or 'Unknown'}")
                    st.write(f"**Company:** {result.company or 'Unknown'}")

                    if result.bio:
                        st.write("**Bio:**")
                        st.write(result.bio)

                    if result.recent_activity:
                        st.write("**Recent Activity:**")
                        for activity in result.recent_activity:
                            st.write(f"• {activity[:200]}")

                    if result.sources:
                        st.write("**Sources:**")
                        for source in result.sources:
                            st.write(f"• {source}")

                except Exception as e:
                    st.error(f"Research failed: {e}")

    with col2:
        st.subheader("Research Company")

        company_domain = st.text_input("Domain (e.g., acme.com)", key="company_domain")
        company_name = st.text_input("Company Name (optional)", key="company_name")

        if st.button("Research Company", disabled=not company_domain):
            with st.spinner("Researching..."):
                try:
                    from src.integrations.tavily_search import TavilyResearcher

                    tavily = TavilyResearcher(st.session_state.settings.tavily_api_key)
                    result = run_async(
                        tavily.research_company(
                            domain=company_domain,
                            name=company_name or None,
                        )
                    )

                    st.success("Research complete!")

                    st.write(f"**Name:** {result.name or 'Unknown'}")
                    st.write(f"**Industry:** {result.industry or 'Unknown'}")

                    if result.description:
                        st.write("**Description:**")
                        st.write(result.description)

                    if result.recent_news:
                        st.write("**Recent News:**")
                        for news in result.recent_news:
                            st.write(f"• {news}")

                    if result.key_facts:
                        st.write("**Key Facts:**")
                        for fact in result.key_facts:
                            st.write(f"• {fact[:200]}")

                    if result.sources:
                        st.write("**Sources:**")
                        for source in result.sources:
                            st.write(f"• {source}")

                except Exception as e:
                    st.error(f"Research failed: {e}")


# Settings Page
elif page == "Settings":
    st.title("⚙️ Settings")

    if not load_clients():
        st.stop()

    st.subheader("Current Configuration")

    settings = st.session_state.settings

    st.write(f"**User Email:** {settings.user_email}")
    st.write(f"**User Domain:** {settings.user_domain}")
    st.write(f"**From Email:** {settings.from_email}")
    st.write(f"**Claude Model:** {settings.anthropic_model}")
    st.write(f"**Prep Minutes Before:** {settings.prep_minutes_before}")

    st.markdown("---")

    st.subheader("User Preferences")

    try:
        current_prefs = st.session_state.db.user_settings.get(settings.user_email)

        prep_minutes = st.slider(
            "Send dossier X minutes before meeting",
            min_value=5,
            max_value=60,
            value=current_prefs.get("prep_minutes", 15),
        )

        research_depth = st.selectbox(
            "Research depth",
            ["basic", "standard", "thorough"],
            index=["basic", "standard", "thorough"].index(
                current_prefs.get("research_depth", "standard")
            ),
        )

        include_company_news = st.checkbox(
            "Include recent company news",
            value=current_prefs.get("include_company_news", True),
        )

        include_talking_points = st.checkbox(
            "Generate talking points",
            value=current_prefs.get("include_talking_points", True),
        )

        if st.button("Save Settings"):
            new_prefs = {
                "prep_minutes": prep_minutes,
                "research_depth": research_depth,
                "include_company_news": include_company_news,
                "include_talking_points": include_talking_points,
            }
            st.session_state.db.user_settings.update(settings.user_email, new_prefs)
            st.success("Settings saved!")

    except Exception as e:
        st.error(f"Failed to load preferences: {e}")

    st.markdown("---")

    st.subheader("Cache Management")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Clear Person Cache"):
            st.warning("This would clear all cached person research. Not implemented in UI.")

    with col2:
        if st.button("Clear Company Cache"):
            st.warning("This would clear all cached company research. Not implemented in UI.")

    st.markdown("---")

    st.subheader("API Status")

    with st.expander("Test API Connections"):
        if st.button("Test All APIs"):
            with st.spinner("Testing..."):
                # Test Supabase
                try:
                    st.session_state.db.processed_meetings.get_recent(limit=1)
                    st.success("✅ Supabase: Connected")
                except Exception as e:
                    st.error(f"❌ Supabase: {e}")

                # Test Tavily
                try:
                    from src.integrations.tavily_search import TavilyResearcher
                    tavily = TavilyResearcher(settings.tavily_api_key)
                    # Just check client is created, don't make API call
                    st.success("✅ Tavily: API key configured")
                except Exception as e:
                    st.error(f"❌ Tavily: {e}")

                # Test Anthropic
                try:
                    from src.integrations.anthropic_llm import AnthropicLLM
                    llm = AnthropicLLM(api_key=settings.anthropic_api_key)
                    st.success("✅ Anthropic: API key configured")
                except Exception as e:
                    st.error(f"❌ Anthropic: {e}")

                # Test Resend
                try:
                    from src.integrations.resend_email import ResendEmailer
                    emailer = ResendEmailer(
                        api_key=settings.resend_api_key,
                        from_email=settings.from_email,
                    )
                    st.success("✅ Resend: API key configured")
                except Exception as e:
                    st.error(f"❌ Resend: {e}")


# Footer
st.sidebar.markdown("---")
st.sidebar.caption("Meeting Prep Agent v0.1.0")
st.sidebar.caption("Powered by Claude, Tavily, and LangGraph")
