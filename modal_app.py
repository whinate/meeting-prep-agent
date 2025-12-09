"""Modal deployment for the Meeting Prep Agent."""

import modal

# Define the Modal app
app = modal.App("meeting-prep-agent")

# Define the container image with dependencies
image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install_from_requirements("requirements.txt")
    .copy_local_dir("src", "/root/src")
)

# Secrets (configure these in Modal dashboard)
# modal secret create google-calendar-credentials GOOGLE_CREDENTIALS_JSON='...' GOOGLE_TOKEN_JSON='...'
# modal secret create anthropic-api-key ANTHROPIC_API_KEY='sk-ant-...'
# modal secret create tavily-api-key TAVILY_API_KEY='tvly-...'
# modal secret create resend-api-key RESEND_API_KEY='re_...' FROM_EMAIL='...'
# modal secret create supabase-credentials SUPABASE_URL='...' SUPABASE_KEY='...'
# modal secret create user-config USER_EMAIL='...' USER_DOMAIN='...'


def get_settings():
    """Load settings from environment (populated by Modal secrets)."""
    import os
    import sys

    # Add src to path
    sys.path.insert(0, "/root")

    from src.config import Settings

    return Settings(
        google_credentials_json=os.environ["GOOGLE_CREDENTIALS_JSON"],
        google_token_json=os.environ.get("GOOGLE_TOKEN_JSON", ""),
        anthropic_api_key=os.environ["ANTHROPIC_API_KEY"],
        tavily_api_key=os.environ["TAVILY_API_KEY"],
        resend_api_key=os.environ["RESEND_API_KEY"],
        from_email=os.environ.get("FROM_EMAIL", "dossiers@example.com"),
        supabase_url=os.environ["SUPABASE_URL"],
        supabase_key=os.environ["SUPABASE_KEY"],
        user_email=os.environ["USER_EMAIL"],
        user_domain=os.environ["USER_DOMAIN"],
    )


@app.function(
    image=image,
    secrets=[
        modal.Secret.from_name("google-calendar-credentials"),
        modal.Secret.from_name("anthropic-api-key"),
        modal.Secret.from_name("tavily-api-key"),
        modal.Secret.from_name("resend-api-key"),
        modal.Secret.from_name("supabase-credentials"),
        modal.Secret.from_name("user-config"),
    ],
    schedule=modal.Cron("*/5 * * * *"),  # Every 5 minutes
    timeout=300,  # 5 minute timeout
)
async def scheduled_check():
    """
    Scheduled function that checks calendar and processes meetings.

    Runs every 5 minutes and processes any meetings starting in the next 15-20 minutes.
    """
    import sys
    sys.path.insert(0, "/root")

    from src.agent.langgraph.graph import LangGraphPipeline

    print("Running scheduled calendar check...")

    settings = get_settings()
    pipeline = LangGraphPipeline.from_settings(settings)

    dossiers = await pipeline.run(
        minutes_ahead=20,
        minutes_behind=15,
        send_email=True,
    )

    result = {
        "processed": len(dossiers),
        "meetings": [d.meeting.title for d in dossiers],
    }

    print(f"Processed {len(dossiers)} meetings")
    return result


@app.function(
    image=image,
    secrets=[
        modal.Secret.from_name("google-calendar-credentials"),
        modal.Secret.from_name("anthropic-api-key"),
        modal.Secret.from_name("tavily-api-key"),
        modal.Secret.from_name("resend-api-key"),
        modal.Secret.from_name("supabase-credentials"),
        modal.Secret.from_name("user-config"),
    ],
    timeout=120,
)
async def process_single_meeting(meeting_id: str, send_email: bool = True):
    """
    Manually trigger processing for a specific meeting.

    Args:
        meeting_id: Google Calendar event ID
        send_email: Whether to send the dossier email
    """
    import sys
    sys.path.insert(0, "/root")

    from src.agent.langgraph.graph import LangGraphPipeline

    print(f"Processing meeting: {meeting_id}")

    settings = get_settings()
    pipeline = LangGraphPipeline.from_settings(settings)

    dossier = await pipeline.process_meeting_by_id(meeting_id, send_email=send_email)

    if not dossier:
        return {"error": "Meeting not found", "meeting_id": meeting_id}

    return {
        "success": True,
        "meeting": dossier.meeting.title,
        "talking_points": len(dossier.talking_points),
        "people_researched": len(dossier.people),
        "companies_researched": len(dossier.companies),
    }


@app.function(
    image=image,
    secrets=[
        modal.Secret.from_name("google-calendar-credentials"),
        modal.Secret.from_name("user-config"),
    ],
    timeout=60,
)
async def list_upcoming_meetings(hours_ahead: int = 24):
    """
    List upcoming meetings for debugging/admin.

    Args:
        hours_ahead: How many hours ahead to look
    """
    import sys
    sys.path.insert(0, "/root")

    from src.integrations.google_calendar import GoogleCalendarClient

    settings = get_settings()
    calendar = GoogleCalendarClient.from_settings(settings)

    meetings = calendar.get_upcoming_meetings(
        minutes_ahead=hours_ahead * 60,
        minutes_behind=0,
    )

    return [
        {
            "id": m.id,
            "title": m.title,
            "start_time": m.start_time.isoformat(),
            "attendees": len(m.attendees),
            "external_attendees": len(m.get_external_attendees(settings.user_domain)),
        }
        for m in meetings
    ]


@app.function(
    image=image,
    secrets=[
        modal.Secret.from_name("google-calendar-credentials"),
        modal.Secret.from_name("anthropic-api-key"),
        modal.Secret.from_name("tavily-api-key"),
        modal.Secret.from_name("resend-api-key"),
        modal.Secret.from_name("supabase-credentials"),
        modal.Secret.from_name("user-config"),
    ],
    timeout=120,
)
async def process_next_meeting(send_email: bool = True):
    """
    Find and process the next upcoming external meeting.

    Useful for testing without waiting for the scheduler.
    """
    import sys
    sys.path.insert(0, "/root")

    from src.agent.langgraph.graph import LangGraphPipeline

    settings = get_settings()
    pipeline = LangGraphPipeline.from_settings(settings)

    # Look further ahead to find a meeting
    meetings = pipeline.calendar.get_upcoming_meetings(
        minutes_ahead=60 * 24,  # Next 24 hours
        minutes_behind=0,
    )

    # Find first external meeting
    for meeting in meetings:
        external = meeting.get_external_attendees(settings.user_domain)
        if external:
            print(f"Found external meeting: {meeting.title}")
            dossier = await pipeline.process_meeting(meeting)

            if send_email:
                pipeline.emailer.send_dossier(settings.user_email, dossier)

            return {
                "success": True,
                "meeting": meeting.title,
                "start_time": meeting.start_time.isoformat(),
                "talking_points": dossier.talking_points,
            }

    return {"error": "No upcoming external meetings found"}


@app.local_entrypoint()
def main(
    action: str = "check",
    meeting_id: str = None,
    hours: int = 24,
):
    """
    CLI entrypoint for testing.

    Usage:
        modal run modal_app.py --action check
        modal run modal_app.py --action list --hours 48
        modal run modal_app.py --action process --meeting-id abc123
        modal run modal_app.py --action next
    """
    if action == "check":
        result = scheduled_check.remote()
    elif action == "list":
        result = list_upcoming_meetings.remote(hours)
    elif action == "process" and meeting_id:
        result = process_single_meeting.remote(meeting_id)
    elif action == "next":
        result = process_next_meeting.remote()
    else:
        print("Usage:")
        print("  modal run modal_app.py --action check")
        print("  modal run modal_app.py --action list --hours 48")
        print("  modal run modal_app.py --action process --meeting-id EVENT_ID")
        print("  modal run modal_app.py --action next")
        return

    print(result)
