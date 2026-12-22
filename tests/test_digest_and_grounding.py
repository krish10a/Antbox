"""Tests for daily digest queries, --no-llm mode, grounding guardrail, and LLM fallback."""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from app.db import get_conn
from app.digest import (
    GroundingViolationError,
    build_daily_digest,
    compute_digest_facts,
    is_outside_local_working_hours,
    render_deterministic_summary,
    verify_digest_grounding,
    working_hours_between,
)


def test_working_hours_excludes_weekends():
    # Friday 12:00 UTC -> Monday 12:00 UTC = 24 working hours (Sat/Sun excluded)
    fri = datetime(2026, 10, 9, 12, 0, tzinfo=timezone.utc)
    mon = datetime(2026, 10, 12, 12, 0, tzinfo=timezone.utc)
    assert working_hours_between(fri, mon) == 24.0

    # Monday 00:00 UTC -> Thursday 01:00 UTC = 73 working hours (> 48)
    m0 = datetime(2026, 10, 12, 0, 0, tzinfo=timezone.utc)
    th = datetime(2026, 10, 15, 1, 0, tzinfo=timezone.utc)
    assert working_hours_between(m0, th) == 73.0


def test_recipient_timezone_off_hours_detection():
    # 09:01 IST (03:31 UTC) is 20:31 PDT previous day in Los Angeles -> OFF HOURS for ALPHA!
    sent_utc = datetime(2026, 10, 29, 3, 31, tzinfo=timezone.utc)
    la_off, _, la_hr = is_outside_local_working_hours(sent_utc, "America/Los_Angeles")
    ist_off, _, ist_hr = is_outside_local_working_hours(sent_utc, "Asia/Kolkata")
    assert la_off is True and la_hr == 20
    assert ist_off is False and ist_hr == 9


def test_digest_detects_stuck_dual_account_and_off_hours(client):
    # Stuck >48h: C00901 shortlisted on ALPHA on Mon 2026-10-12 09:00 UTC, as_of Fri 2026-10-16 12:00 UTC (99h)
    client.post("/webhooks/events", json={
        "event_id": "d1", "type": "shortlisted", "candidate_id": "C00901",
        "account": "ALPHA", "requirement_id": "R-ALPHA-001",
        "ts": "2026-10-12T09:00:00Z", "payload": {},
    })
    # Dual-account: C00901 also shortlisted on GAMMA
    client.post("/webhooks/events", json={
        "event_id": "d2", "type": "interview_scheduled", "candidate_id": "C00901",
        "account": "GAMMA", "requirement_id": "R-GAMMA-001",
        "ts": "2026-10-16T12:00:00Z", "payload": {"slot_start": "2026-10-19T11:00:00+05:30"},
    })
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO messages (
                message_id, channel, recipient_type, recipient_id, account,
                requirement_id, template, sent_at, recipient_timezone, delivery_status, error
            ) VALUES (
                'msg_off_01', 'email', 'partner_interviewer', 'alpha-hiring', 'ALPHA',
                'R-ALPHA-001', 'partner_interview_notice', '2026-10-29T03:31:00Z',
                'America/Los_Angeles', 'delivered', NULL
            )
            """
        )

    with get_conn(autocommit=True) as conn:
        facts = compute_digest_facts(conn)

    assert facts["counts"]["stuck_over_48h_total"] == 1
    assert facts["counts"]["dual_account_total"] == 1
    assert facts["counts"]["off_hours_messages_total"] == 1
    assert facts["dual_account_candidates"][0]["candidate_id"] == "C00901"


def test_digest_no_llm_mode_passes_grounding():
    facts = {
        "as_of_date": "2026-11-29",
        "working_hours_rule": "Mon-Fri 24h/day",
        "message_hours_rule": "Mon-Fri 09:00-18:00 local",
        "counts": {
            "stuck_over_48h_total": 12,
            "stuck_by_account": {"ALPHA": 5, "BETA": 3, "GAMMA": 4},
            "dual_account_total": 6,
            "dual_account_with_active_deployment": 2,
            "off_hours_messages_total": 91,
            "off_hours_partner_notices": 45,
            "failed_messages_total": 112,
        },
        "stuck_over_48h_sample": [{"candidate_id": "C00548", "account": "ALPHA", "requirement_id": "R-ALPHA-010", "working_hours_stuck": 120.5, "since_date": "2026-11-20"}],
        "dual_account_candidates": [{"candidate_id": "C00012", "accounts": ["ALPHA", "GAMMA"], "has_active_deployment": True, "details": ["ALPHA:interview_scheduled", "GAMMA:deployed"]}],
        "off_hours_messages_sample": [],
    }
    digest = build_daily_digest(facts, use_llm=False)
    assert digest["provider"] == "deterministic"
    assert digest["db_grounded"] is True
    verify_digest_grounding(digest["summary"], facts)


def test_grounding_fails_when_llm_alters_number():
    facts = {
        "as_of_date": "2026-11-29",
        "working_hours_rule": "Mon-Fri 24h/day",
        "message_hours_rule": "Mon-Fri 09:00-18:00 local",
        "counts": {
            "stuck_over_48h_total": 12,
            "stuck_by_account": {"ALPHA": 5, "BETA": 3, "GAMMA": 4},
            "dual_account_total": 6,
            "dual_account_with_active_deployment": 2,
            "off_hours_messages_total": 91,
            "off_hours_partner_notices": 45,
            "failed_messages_total": 112,
        },
        "stuck_over_48h_sample": [],
        "dual_account_candidates": [],
        "off_hours_messages_sample": [],
    }
    altered = "As of 2026-11-29, 13 candidates are stuck >48 working hours and 91 messages went off-hours."
    with pytest.raises(GroundingViolationError) as exc_info:
        verify_digest_grounding(altered, facts)
    assert "ungrounded_number:13" in exc_info.value.violations


def test_grounding_fails_when_llm_invents_name_or_date():
    facts = {
        "as_of_date": "2026-11-29",
        "working_hours_rule": "Mon-Fri 24h/day",
        "message_hours_rule": "Mon-Fri 09:00-18:00 local",
        "counts": {"stuck_over_48h_total": 12, "stuck_by_account": {"ALPHA": 12}, "dual_account_total": 0, "dual_account_with_active_deployment": 0, "off_hours_messages_total": 0, "off_hours_partner_notices": 0, "failed_messages_total": 0},
        "stuck_over_48h_sample": [],
        "dual_account_candidates": [],
        "off_hours_messages_sample": [],
    }
    hallucinated = "On 2026-12-01, candidate Priya Sharma (C99999) was stuck on ALPHA."
    with pytest.raises(GroundingViolationError) as exc_info:
        verify_digest_grounding(hallucinated, facts)
    v = exc_info.value.violations
    assert "ungrounded_date:2026-12-01" in v
    assert "ungrounded_id:C99999" in v
    assert "ungrounded_name:Priya Sharma" in v


def test_gemini_failure_falls_back_to_nvidia_nim():
    facts = {
        "as_of_date": "2026-11-29",
        "working_hours_rule": "Mon-Fri 24h/day",
        "message_hours_rule": "Mon-Fri 09:00-18:00 local",
        "counts": {
            "stuck_over_48h_total": 12,
            "stuck_by_account": {"ALPHA": 5, "BETA": 3, "GAMMA": 4},
            "dual_account_total": 6,
            "dual_account_with_active_deployment": 2,
            "off_hours_messages_total": 91,
            "off_hours_partner_notices": 45,
            "failed_messages_total": 112,
        },
        "stuck_over_48h_sample": [],
        "dual_account_candidates": [],
        "off_hours_messages_sample": [],
    }
    valid_nvidia_reply = render_deterministic_summary(facts)
    with patch("app.digest._call_gemini", side_effect=RuntimeError("gemini quota exceeded")), \
         patch("app.digest._call_nvidia_nim", return_value=valid_nvidia_reply) as mock_nv:
        digest = build_daily_digest(facts, use_llm=True)
    assert mock_nv.called
    assert digest["provider"] == "nvidia_nim"
    assert digest["db_grounded"] is True
