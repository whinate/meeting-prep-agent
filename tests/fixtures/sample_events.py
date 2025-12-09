"""Sample calendar events for testing."""

from datetime import datetime, timedelta, timezone

# Sample Google Calendar API event response
SAMPLE_SALES_CALL = {
    "id": "sales_call_123",
    "summary": "Sales Call - Acme Corp",
    "description": "Discuss Q1 partnership opportunities and pricing",
    "start": {
        "dateTime": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
    },
    "end": {
        "dateTime": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
    },
    "attendees": [
        {"email": "you@yourcompany.com", "self": True, "responseStatus": "accepted"},
        {"email": "jane.doe@acme.com", "displayName": "Jane Doe", "responseStatus": "accepted"},
        {"email": "john.smith@acme.com", "displayName": "John Smith", "responseStatus": "accepted"},
    ],
    "conferenceData": {
        "entryPoints": [
            {"entryPointType": "video", "uri": "https://meet.google.com/abc-defg-hij"}
        ]
    },
    "htmlLink": "https://calendar.google.com/event?eid=abc123",
}

SAMPLE_INTERVIEW = {
    "id": "interview_456",
    "summary": "Interview - Senior Engineer Candidate",
    "description": "Technical interview for senior backend role",
    "start": {
        "dateTime": (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat(),
    },
    "end": {
        "dateTime": (datetime.now(timezone.utc) + timedelta(hours=4)).isoformat(),
    },
    "attendees": [
        {"email": "you@yourcompany.com", "self": True, "responseStatus": "accepted"},
        {"email": "alex.candidate@gmail.com", "displayName": "Alex Candidate", "responseStatus": "accepted"},
        {"email": "colleague@yourcompany.com", "displayName": "Your Colleague", "responseStatus": "accepted"},
    ],
    "htmlLink": "https://calendar.google.com/event?eid=def456",
}

SAMPLE_INTERNAL_MEETING = {
    "id": "internal_789",
    "summary": "Weekly Team Standup",
    "description": "Weekly sync with the team",
    "start": {
        "dateTime": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
    },
    "end": {
        "dateTime": (datetime.now(timezone.utc) + timedelta(hours=2, minutes=30)).isoformat(),
    },
    "attendees": [
        {"email": "you@yourcompany.com", "self": True, "responseStatus": "accepted"},
        {"email": "colleague1@yourcompany.com", "displayName": "Colleague 1", "responseStatus": "accepted"},
        {"email": "colleague2@yourcompany.com", "displayName": "Colleague 2", "responseStatus": "accepted"},
    ],
    "htmlLink": "https://calendar.google.com/event?eid=ghi789",
}

SAMPLE_INVESTOR_MEETING = {
    "id": "investor_abc",
    "summary": "Investor Update - Series A Discussion",
    "description": "Quarterly update with lead investors",
    "start": {
        "dateTime": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
    },
    "end": {
        "dateTime": (datetime.now(timezone.utc) + timedelta(days=1, hours=1)).isoformat(),
    },
    "attendees": [
        {"email": "you@yourcompany.com", "self": True, "responseStatus": "accepted"},
        {"email": "partner@sequoia.com", "displayName": "VC Partner", "responseStatus": "accepted"},
    ],
    "conferenceData": {
        "entryPoints": [
            {"entryPointType": "video", "uri": "https://zoom.us/j/123456789"}
        ]
    },
    "htmlLink": "https://calendar.google.com/event?eid=jkl012",
}

ALL_SAMPLE_EVENTS = [
    SAMPLE_SALES_CALL,
    SAMPLE_INTERVIEW,
    SAMPLE_INTERNAL_MEETING,
    SAMPLE_INVESTOR_MEETING,
]
