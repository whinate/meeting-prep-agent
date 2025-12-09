#!/usr/bin/env python3
"""
Test script to run the pipeline manually.

Usage:
    python scripts/test_pipeline.py                    # Check upcoming meetings
    python scripts/test_pipeline.py --research         # Research next external meeting
    python scripts/test_pipeline.py --meeting-id ID    # Research specific meeting
    python scripts/test_pipeline.py --langgraph        # Use LangGraph pipeline
"""

import argparse
import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))


async def main():
    parser = argparse.ArgumentParser(description="Test the meeting prep pipeline")
    parser.add_argument("--research", action="store_true", help="Research the next external meeting")
    parser.add_argument("--meeting-id", type=str, help="Research a specific meeting by ID")
    parser.add_argument("--langgraph", action="store_true", help="Use LangGraph pipeline (default: raw)")
    parser.add_argument("--no-email", action="store_true", help="Don't send email")
    parser.add_argument("--hours", type=int, default=24, help="Hours ahead to look for meetings")

    args = parser.parse_args()

    from src.config import get_settings

    print("Loading settings...")
    settings = get_settings()
    print(f"  User: {settings.user_email}")
    print(f"  Domain: {settings.user_domain}")
    print()

    # Choose pipeline
    if args.langgraph:
        from src.agent.langgraph.graph import LangGraphPipeline
        print("Using LangGraph pipeline")
        pipeline = LangGraphPipeline.from_settings(settings)
    else:
        from src.agent.raw.pipeline import RawPipeline
        print("Using Raw pipeline")
        pipeline = RawPipeline.from_settings(settings)

    # List upcoming meetings
    print()
    print(f"Checking calendar (next {args.hours} hours)...")
    meetings = pipeline.calendar.get_upcoming_meetings(
        minutes_ahead=args.hours * 60,
        minutes_behind=0,
    )

    print(f"Found {len(meetings)} meetings:")
    for meeting in meetings:
        external = meeting.get_external_attendees(settings.user_domain)
        external_str = f"({len(external)} external)" if external else "(internal)"
        time_str = meeting.start_time.strftime("%a %I:%M %p")
        print(f"  - {meeting.title} @ {time_str} {external_str}")
        print(f"    ID: {meeting.id}")

    print()

    # Research specific meeting
    if args.meeting_id:
        print(f"Researching meeting: {args.meeting_id}")
        dossier = await pipeline.process_meeting_by_id(
            args.meeting_id,
            send_email=not args.no_email,
        )
        if dossier:
            print_dossier(dossier)
        else:
            print("Meeting not found")

    # Research next external meeting
    elif args.research:
        print("Finding next external meeting...")
        for meeting in meetings:
            external = meeting.get_external_attendees(settings.user_domain)
            if external:
                print(f"Researching: {meeting.title}")
                print(f"  Attendees: {', '.join(a.name or a.email for a in external)}")
                print()

                dossier = await pipeline.process_meeting(meeting)

                if not args.no_email:
                    from src.integrations.resend_email import ResendEmailer
                    emailer = ResendEmailer(
                        api_key=settings.resend_api_key,
                        from_email=settings.from_email,
                    )
                    emailer.send_dossier(settings.user_email, dossier)
                    print(f"Email sent to {settings.user_email}")

                print_dossier(dossier)
                break
        else:
            print("No external meetings found")


def print_dossier(dossier):
    """Pretty print a dossier."""
    print()
    print("=" * 60)
    print(f"DOSSIER: {dossier.meeting.title}")
    print("=" * 60)
    print()

    print("TALKING POINTS:")
    for i, point in enumerate(dossier.talking_points, 1):
        print(f"  {i}. {point}")
    print()

    print("RISKS & OPPORTUNITIES:")
    for item in dossier.risks_and_opportunities:
        print(f"  • {item}")
    print()

    print("PEOPLE RESEARCHED:")
    for person in dossier.people:
        name = person.name or person.email
        title = f" - {person.title}" if person.title else ""
        company = f" at {person.company}" if person.company else ""
        print(f"  • {name}{title}{company}")
        if person.bio:
            print(f"    {person.bio[:150]}...")
    print()

    print("COMPANIES RESEARCHED:")
    for company in dossier.companies:
        name = company.name or company.domain
        industry = f" ({company.industry})" if company.industry else ""
        print(f"  • {name}{industry}")
        if company.description:
            print(f"    {company.description[:150]}...")
    print()


if __name__ == "__main__":
    asyncio.run(main())
