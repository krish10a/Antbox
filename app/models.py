"""Canonical Pydantic models for AntBox event ingestion and API responses."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

VALID_ACCOUNTS = {"ALPHA", "BETA", "GAMMA"}

EVENT_TYPE_MAP: dict[str, str] = {
    # Schema v1 (snake_case)
    "application_received": "application_received",
    "sprint_submitted": "sprint_submitted",
    "shortlisted": "shortlisted",
    "interview_scheduled": "interview_scheduled",
    "interview_attended": "interview_attended",
    "offer_sent": "offer_sent",
    "deployed": "deployed",
    "offboarded": "offboarded",
    # Schema v2 (dot.case)
    "application.received": "application_received",
    "sprint.submitted": "sprint_submitted",
    "candidate.shortlisted": "shortlisted",
    "interview.scheduled": "interview_scheduled",
    "interview.completed": "interview_attended",
    "offer.sent": "offer_sent",
    "placement.confirmed": "deployed",
    "placement.ended": "offboarded",
    # Non-stage-advancing event (upstream mislabeled events in pack)
    "interview.feedback_added": "interview_feedback_added",
}

STAGE_RANK: dict[str, int] = {
    "application_received": 1,
    "sprint_submitted": 2,
    "shortlisted": 3,
    "interview_scheduled": 4,
    "interview_attended": 5,
    "offer_sent": 6,
    "deployed": 7,
    "offboarded": 8,
}


class NormalizedEvent(BaseModel):
    idempotency_key: str
    event_id: str
    schema_version: str
    raw_event_type: str
    canonical_event_type: str
    candidate_id: str
    account: str | None = None
    requirement_id: str | None = None
    occurred_at: datetime
    slot_start: datetime | None = None
    slot_timezone: str | None = None
    rescheduled: bool = False
    deployment_id: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    sprint_score: int | None = None
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class IngestResponse(BaseModel):
    status: str
    event_id: str
    schema_version: str
    canonical_event_type: str
    duplicate: bool = False
    candidate_state_stage: str | None = None


class DeadLetterResponse(BaseModel):
    status: str = "dead_lettered"
    dead_letter_id: int
    error_reason: str
    schema_version_detected: str | None = None
    event_id_detected: str | None = None
    duplicate: bool = False
