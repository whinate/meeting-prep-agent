"""Tests for the extractor node."""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

from src.agent.raw.extractor import extract_meeting_info
from src.models import Attendee, Meeting, MeetingType


class TestExtractor:
    @pytest.fixture
    def sample_meeting(self):
        return Meeting(
            id="test123",
            title="Sales Call - Acme Corp",
            description="Discuss partnership opportunities",
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc),
            attendees=[
                Attendee(email="me@mycompany.com", is_self=True),
                Attendee(email="jane@acme.com", name="Jane Doe"),
                Attendee(email="john@acme.com", name="John Smith"),
            ],
        )

    @pytest.fixture
    def mock_llm(self):
        llm = MagicMock()
        llm.extract_meeting_context = AsyncMock(return_value={
            "type": MeetingType.SALES_CALL,
            "topics": ["partnership", "pricing"],
            "context": "Sales discussion with Acme Corp",
        })
        return llm

    @pytest.mark.asyncio
    async def test_extracts_external_attendees(self, sample_meeting, mock_llm):
        result = await extract_meeting_info(
            meeting=sample_meeting,
            user_domain="mycompany.com",
            llm=mock_llm,
        )

        assert len(result.attendees) == 2
        assert all(a.domain == "acme.com" for a in result.attendees)

    @pytest.mark.asyncio
    async def test_extracts_companies(self, sample_meeting, mock_llm):
        result = await extract_meeting_info(
            meeting=sample_meeting,
            user_domain="mycompany.com",
            llm=mock_llm,
        )

        assert len(result.companies) == 1
        assert result.companies[0].domain == "acme.com"

    @pytest.mark.asyncio
    async def test_extracts_meeting_type(self, sample_meeting, mock_llm):
        result = await extract_meeting_info(
            meeting=sample_meeting,
            user_domain="mycompany.com",
            llm=mock_llm,
        )

        assert result.meeting_type == MeetingType.SALES_CALL

    @pytest.mark.asyncio
    async def test_extracts_topics(self, sample_meeting, mock_llm):
        result = await extract_meeting_info(
            meeting=sample_meeting,
            user_domain="mycompany.com",
            llm=mock_llm,
        )

        assert "partnership" in result.topics
        assert "pricing" in result.topics

    @pytest.mark.asyncio
    async def test_handles_no_external_attendees(self, mock_llm):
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

        result = await extract_meeting_info(
            meeting=meeting,
            user_domain="mycompany.com",
            llm=mock_llm,
        )

        assert len(result.attendees) == 0
        assert len(result.companies) == 0
