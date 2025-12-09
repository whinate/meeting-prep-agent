"""Tests for data models."""

import pytest
from datetime import datetime, timezone

from src.models import (
    Attendee,
    Company,
    Meeting,
    MeetingType,
    PersonResearch,
    CompanyResearch,
    Dossier,
)


class TestAttendee:
    def test_domain_extraction(self):
        attendee = Attendee(email="jane.doe@acme.com", name="Jane Doe")
        assert attendee.domain == "acme.com"

    def test_is_external(self):
        attendee = Attendee(email="jane.doe@acme.com", name="Jane Doe")
        assert attendee.is_external("mycompany.com") is True
        assert attendee.is_external("acme.com") is False

    def test_self_is_not_external(self):
        attendee = Attendee(email="me@acme.com", name="Me", is_self=True)
        assert attendee.is_external("acme.com") is False
        assert attendee.is_external("other.com") is False  # Self is never external


class TestCompany:
    def test_from_domain(self):
        company = Company.from_domain("acme-corp.com")
        assert company.domain == "acme-corp.com"
        assert company.name == "Acme Corp"

    def test_from_domain_simple(self):
        company = Company.from_domain("stripe.com")
        assert company.name == "Stripe"


class TestMeeting:
    @pytest.fixture
    def sample_meeting(self):
        return Meeting(
            id="test123",
            title="Sales Call",
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc),
            attendees=[
                Attendee(email="me@mycompany.com", is_self=True),
                Attendee(email="jane@acme.com", name="Jane"),
                Attendee(email="john@acme.com", name="John"),
                Attendee(email="colleague@mycompany.com", name="Colleague"),
            ],
        )

    def test_get_external_attendees(self, sample_meeting):
        external = sample_meeting.get_external_attendees("mycompany.com")
        assert len(external) == 2
        assert all(a.domain == "acme.com" for a in external)

    def test_get_companies(self, sample_meeting):
        companies = sample_meeting.get_companies("mycompany.com")
        assert len(companies) == 1
        assert companies[0].domain == "acme.com"

    def test_no_external_attendees(self):
        meeting = Meeting(
            id="internal",
            title="Team Sync",
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc),
            attendees=[
                Attendee(email="me@mycompany.com", is_self=True),
                Attendee(email="colleague@mycompany.com"),
            ],
        )
        external = meeting.get_external_attendees("mycompany.com")
        assert len(external) == 0


class TestDossier:
    def test_email_subject(self):
        meeting = Meeting(
            id="test",
            title="Important Sales Call",
            start_time=datetime(2024, 1, 15, 10, 30, tzinfo=timezone.utc),
            end_time=datetime(2024, 1, 15, 11, 30, tzinfo=timezone.utc),
        )
        dossier = Dossier(meeting=meeting)
        subject = dossier.to_email_subject()
        assert "Important Sales Call" in subject
        assert "10:30" in subject
