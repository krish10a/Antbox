"""Tests for idempotency and arrival-order independence."""

from __future__ import annotations

from app.db import get_conn


def _sample_lifecycle():
    return [
        {
            "event_id": "evt_lc_1",
            "type": "shortlisted",
            "candidate_id": "C00500",
            "account": "ALPHA",
            "requirement_id": "R-ALPHA-010",
            "ts": "2026-10-10T10:00:00-07:00",
            "payload": {},
        },
        {
            "event_id": "evt_lc_2",
            "type": "interview_scheduled",
            "candidate_id": "C00500",
            "account": "ALPHA",
            "requirement_id": "R-ALPHA-010",
            "ts": "2026-10-11T10:00:00-07:00",
            "payload": {"slot_start": "2026-10-13T10:00:00-07:00"},
        },
        {
            "schema_version": 2,
            "id": "evt_lc_3",
            "event_type": "interview.completed",
            "occurred_at": 1791914400000,
            "data": {"candidate": {"id": "C00500"}, "account_code": "alpha", "req_id": "R-ALPHA-010"},
        },
        {
            "schema_version": 2,
            "id": "evt_lc_4",
            "event_type": "offer.sent",
            "occurred_at": 1792000800000,
            "data": {"candidate": {"id": "C00500"}, "account_code": "alpha", "req_id": "R-ALPHA-010"},
        },
    ]


def test_duplicate_replay_is_idempotent(client):
    evt = _sample_lifecycle()[0]
    r1 = client.post("/webhooks/events", json=evt)
    r2 = client.post("/webhooks/events", json=evt)
    assert r1.status_code == 200 and r1.json()["duplicate"] is False
    assert r2.status_code == 200 and r2.json()["duplicate"] is True

    with get_conn(autocommit=True) as conn:
        cnt = conn.execute("SELECT COUNT(*) AS c FROM raw_events").fetchone()["c"]
        assert cnt == 1


def test_late_older_event_does_not_regress_stage(client):
    events = _sample_lifecycle()
    # Deliver offer.sent first, then older shortlisted event
    client.post("/webhooks/events", json=events[3])
    r = client.post("/webhooks/events", json=events[0])
    assert r.status_code == 200
    assert r.json()["candidate_state_stage"] == "offer_sent"

    with get_conn(autocommit=True) as conn:
        st = conn.execute(
            "SELECT current_stage, stage_rank, last_event_id FROM candidate_state WHERE candidate_id = 'C00500'"
        ).fetchone()
        assert st["current_stage"] == "offer_sent"
        assert st["stage_rank"] == 6
        assert st["last_event_id"] == "evt_lc_4"


def test_reverse_order_replay_matches_forward_order(client):
    events = _sample_lifecycle()
    for e in events:
        client.post("/webhooks/events", json=e)
    with get_conn(autocommit=True) as conn:
        fwd = conn.execute(
            "SELECT current_stage, stage_rank, stage_occurred_at, last_event_id, last_event_at FROM candidate_state"
        ).fetchall()
        conn.execute("TRUNCATE raw_events, candidate_state RESTART IDENTITY")

    for e in reversed(events):
        client.post("/webhooks/events", json=e)
    with get_conn(autocommit=True) as conn:
        rev = conn.execute(
            "SELECT current_stage, stage_rank, stage_occurred_at, last_event_id, last_event_at FROM candidate_state"
        ).fetchall()
    assert fwd == rev


def test_sprint_score_is_order_independent(client):
    older = {
        "event_id": "evt_sp_1",
        "type": "sprint_submitted",
        "candidate_id": "C00777",
        "account": None,
        "requirement_id": None,
        "ts": "2026-10-10T10:00:00+05:30",
        "payload": {"score": 55},
    }
    newer = {
        "event_id": "evt_sp_2",
        "type": "sprint_submitted",
        "candidate_id": "C00777",
        "account": None,
        "requirement_id": None,
        "ts": "2026-10-12T10:00:00+05:30",
        "payload": {"score": 82},
    }
    # Newer first, older second -> must still keep 82!
    client.post("/webhooks/events", json=newer)
    client.post("/webhooks/events", json=older)
    with get_conn(autocommit=True) as conn:
        score = conn.execute(
            "SELECT sprint_score FROM candidate_state WHERE candidate_id = 'C00777'"
        ).fetchone()["sprint_score"]
    assert score == 82
