"""Resend email integration for sending dossiers."""

from datetime import datetime

import resend

from src.models import Dossier


class ResendEmailer:
    """Send meeting prep dossiers via Resend."""

    def __init__(self, api_key: str, from_email: str):
        resend.api_key = api_key
        self.from_email = from_email

    def send_dossier(
        self,
        to_email: str,
        dossier: Dossier,
    ) -> bool:
        """
        Send a formatted dossier email.

        Returns:
            True if sent successfully
        """
        subject = dossier.to_email_subject()
        html_content = self._format_dossier_html(dossier)
        text_content = self._format_dossier_text(dossier)

        try:
            resend.Emails.send(
                {
                    "from": self.from_email,
                    "to": [to_email],
                    "subject": subject,
                    "html": html_content,
                    "text": text_content,
                }
            )
            return True
        except Exception as e:
            print(f"Failed to send email: {e}")
            raise

    def _format_dossier_html(self, dossier: Dossier) -> str:
        """Convert dossier to HTML email."""
        meeting = dossier.meeting
        time_str = meeting.start_time.strftime("%A, %B %d at %I:%M %p")

        # Build people section
        people_html = ""
        for person in dossier.people:
            name = person.name or person.email
            title_company = ""
            if person.title and person.company:
                title_company = f"{person.title} at {person.company}"
            elif person.company:
                title_company = f"at {person.company}"
            elif person.title:
                title_company = person.title

            bio_html = f"<p style='color: #555;'>{person.bio}</p>" if person.bio else ""

            activity_html = ""
            if person.recent_activity:
                activity_items = "".join(
                    f"<li style='margin-bottom: 4px;'>{activity}</li>"
                    for activity in person.recent_activity[:2]
                )
                activity_html = f"""
                <p style='margin: 8px 0 4px; font-weight: 500;'>Recent Activity:</p>
                <ul style='margin: 0; padding-left: 20px; color: #555;'>{activity_items}</ul>
                """

            people_html += f"""
            <div style='background: #f8f9fa; padding: 16px; border-radius: 8px; margin-bottom: 12px;'>
                <h3 style='margin: 0 0 4px; color: #1a1a1a;'>{name}</h3>
                <p style='margin: 0 0 8px; color: #666; font-size: 14px;'>{title_company}</p>
                {bio_html}
                {activity_html}
            </div>
            """

        # Build companies section
        companies_html = ""
        for company in dossier.companies:
            name = company.name or company.domain
            industry_html = f"<span style='color: #666;'>({company.industry})</span>" if company.industry else ""

            desc_html = f"<p style='color: #555;'>{company.description}</p>" if company.description else ""

            news_html = ""
            if company.recent_news:
                news_items = "".join(
                    f"<li style='margin-bottom: 4px;'>{news}</li>"
                    for news in company.recent_news[:3]
                )
                news_html = f"""
                <p style='margin: 8px 0 4px; font-weight: 500;'>Recent News:</p>
                <ul style='margin: 0; padding-left: 20px; color: #555;'>{news_items}</ul>
                """

            facts_html = ""
            if company.key_facts:
                facts_items = "".join(
                    f"<li style='margin-bottom: 4px;'>{fact}</li>"
                    for fact in company.key_facts[:2]
                )
                facts_html = f"""
                <p style='margin: 8px 0 4px; font-weight: 500;'>Key Facts:</p>
                <ul style='margin: 0; padding-left: 20px; color: #555;'>{facts_items}</ul>
                """

            companies_html += f"""
            <div style='background: #f8f9fa; padding: 16px; border-radius: 8px; margin-bottom: 12px;'>
                <h3 style='margin: 0 0 8px; color: #1a1a1a;'>{name} {industry_html}</h3>
                {desc_html}
                {news_html}
                {facts_html}
            </div>
            """

        # Build talking points section
        talking_points_html = ""
        if dossier.talking_points:
            points_items = "".join(
                f"<li style='margin-bottom: 8px;'>{point}</li>"
                for point in dossier.talking_points
            )
            talking_points_html = f"""
            <div style='background: #e8f4e8; padding: 16px; border-radius: 8px; margin-bottom: 20px;'>
                <h2 style='margin: 0 0 12px; color: #1a1a1a; font-size: 18px;'>Suggested Talking Points</h2>
                <ol style='margin: 0; padding-left: 20px; color: #333;'>{points_items}</ol>
            </div>
            """

        # Build risks/opportunities section
        risks_html = ""
        if dossier.risks_and_opportunities:
            risks_items = "".join(
                f"<li style='margin-bottom: 8px;'>{item}</li>"
                for item in dossier.risks_and_opportunities
            )
            risks_html = f"""
            <div style='background: #fff3e0; padding: 16px; border-radius: 8px; margin-bottom: 20px;'>
                <h2 style='margin: 0 0 12px; color: #1a1a1a; font-size: 18px;'>Risks & Opportunities</h2>
                <ul style='margin: 0; padding-left: 20px; color: #333; list-style: none;'>{risks_items}</ul>
            </div>
            """

        # Meeting link
        meeting_link_html = ""
        if meeting.meet_link:
            meeting_link_html = f"""
            <a href='{meeting.meet_link}' style='display: inline-block; background: #1a73e8; color: white; padding: 12px 24px; border-radius: 6px; text-decoration: none; font-weight: 500;'>
                Join Meeting
            </a>
            """

        return f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
</head>
<body style='font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; color: #1a1a1a;'>

    <div style='background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 24px; border-radius: 12px; margin-bottom: 24px;'>
        <h1 style='margin: 0 0 8px; color: white; font-size: 24px;'>{meeting.title}</h1>
        <p style='margin: 0; color: rgba(255,255,255,0.9); font-size: 16px;'>
            {time_str}
        </p>
        <p style='margin: 8px 0 0; color: rgba(255,255,255,0.8); font-size: 14px;'>
            {len(meeting.attendees)} attendees
        </p>
    </div>

    {talking_points_html}

    {risks_html}

    <h2 style='margin: 24px 0 12px; color: #1a1a1a; font-size: 18px; border-bottom: 2px solid #eee; padding-bottom: 8px;'>
        People You're Meeting
    </h2>
    {people_html or "<p style='color: #666;'>No external attendees found.</p>"}

    <h2 style='margin: 24px 0 12px; color: #1a1a1a; font-size: 18px; border-bottom: 2px solid #eee; padding-bottom: 8px;'>
        Companies
    </h2>
    {companies_html or "<p style='color: #666;'>No company information found.</p>"}

    <div style='text-align: center; margin: 32px 0;'>
        {meeting_link_html}
    </div>

    <hr style='border: none; border-top: 1px solid #eee; margin: 32px 0;'>

    <p style='color: #999; font-size: 12px; text-align: center;'>
        Generated by Deep Dive Meeting Prep Agent<br>
        {dossier.generated_at.strftime("%Y-%m-%d %H:%M UTC")}
    </p>

</body>
</html>
"""

    def _format_dossier_text(self, dossier: Dossier) -> str:
        """Convert dossier to plain text email."""
        meeting = dossier.meeting
        time_str = meeting.start_time.strftime("%A, %B %d at %I:%M %p")

        lines = [
            f"MEETING: {meeting.title}",
            f"TIME: {time_str}",
            f"ATTENDEES: {len(meeting.attendees)}",
            "",
        ]

        if dossier.talking_points:
            lines.append("SUGGESTED TALKING POINTS")
            lines.append("-" * 30)
            for i, point in enumerate(dossier.talking_points, 1):
                lines.append(f"{i}. {point}")
            lines.append("")

        if dossier.risks_and_opportunities:
            lines.append("RISKS & OPPORTUNITIES")
            lines.append("-" * 30)
            for item in dossier.risks_and_opportunities:
                lines.append(f"- {item}")
            lines.append("")

        lines.append("PEOPLE YOU'RE MEETING")
        lines.append("-" * 30)
        for person in dossier.people:
            name = person.name or person.email
            lines.append(f"\n{name}")
            if person.title:
                lines.append(f"  Title: {person.title}")
            if person.company:
                lines.append(f"  Company: {person.company}")
            if person.bio:
                lines.append(f"  Background: {person.bio[:200]}")
            if person.recent_activity:
                lines.append("  Recent Activity:")
                for activity in person.recent_activity[:2]:
                    lines.append(f"    - {activity[:100]}")

        lines.append("")
        lines.append("COMPANIES")
        lines.append("-" * 30)
        for company in dossier.companies:
            name = company.name or company.domain
            lines.append(f"\n{name}")
            if company.industry:
                lines.append(f"  Industry: {company.industry}")
            if company.description:
                lines.append(f"  About: {company.description[:200]}")
            if company.recent_news:
                lines.append("  Recent News:")
                for news in company.recent_news[:2]:
                    lines.append(f"    - {news[:100]}")

        if meeting.meet_link:
            lines.append("")
            lines.append(f"JOIN MEETING: {meeting.meet_link}")

        lines.append("")
        lines.append("-" * 30)
        lines.append(f"Generated by Deep Dive Meeting Prep Agent")
        lines.append(f"{dossier.generated_at.strftime('%Y-%m-%d %H:%M UTC')}")

        return "\n".join(lines)
