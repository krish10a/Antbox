"""Tests for /health endpoint and schema v1/v2 event ingestion."""

from __future__ import annotations

from app.db import get_conn


def test_health_endpoint_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["db"] == "ok"
    assert body["event_count"] == 0
    assert body["dead_letter_count"] == 0


def test_ingest_schema_v1_event(client):
    payload = {
        "event_id": "evt_v1_001",
        "type": "interview_scheduled",
        "candidate_id": "C00100",
        "account": "ALPHA",
        "requirement_id": "R-ALPHA-001",
        "ts": "2026-10-12T10:00:00-07:00",
        "payload": {
            "slot_start": "2026-10-14T11:00:00-07:00",
            "slot_timezone": "America/Los_Angeles",
        },
    }
    resp = client.post("/webhooks/events", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ingested"
    assert body["schema_version"] == "v1"
    assert body["canonical_event_type"] == "interview_scheduled"
    assert body["duplicate"] is False

    with get_conn(autocommit=True) as conn:
        row = conn.execute("SELECT * FROM raw_events WHERE event_id = 'evt_v1_001'").fetchone()
        assert row is not None
        assert row["account"] == "ALPHA"
        assert row["candidate_id"] == "C00100"


def test_ingest_schema_v2_event_epoch_ms_and_lowercase_account(client):
    payload = {
        "schema_version": 2,
        "id": "evt_v2_001",
        "event_type": "placement.confirmed",
        "occurred_at": 1793559722058,
        "data": {
            "candidate": {"id": "C00200"},
            "account_code": "gamma",
            "req_id": "R-GAMMA-015",
            "deployment_id": "D0200",
            "start_date": "2026-11-09",
        },
    }
    resp = client.post("/webhooks/events", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ingested"
    assert body["schema_version"] == "v2"
    assert body["canonical_event_type"] == "deployed"

    with get_conn(autocommit=True) as conn:
        row = conn.execute("SELECT * FROM raw_events WHERE event_id = 'evt_v2_001'").fetchone()
        assert row["account"] == "GAMMA"
        assert row["deployment_id"] == "D0200"
        assert str(row["start_date"]) == "2026-11-09"


def test_ingest_v2_feedback_added_does_not_overwrite_stage(client):
    client.post("/webhooks/events", json={
        "event_id": "evt_stage_1",
        "type": "shortlisted",
        "candidate_id": "C00300",
        "account": "BETA",
        "requirement_id": "R-BETA-001",
        "ts": "2026-10-12T10:00:00+02:00",
        "payload": {},
    })
    resp = client.post("/webhooks/events", json={
        "schema_version": 2,
        "id": "evt_fb_1",
        "event_type": "interview.feedback_added",
        "occurred_at": 1791800000000,
        "data": {
            "candidate": {"id": "C00300"},
            "account_code": "beta",
            "req_id": "R-BETA-001",
            "score": 88,
        },
    })
    assert resp.status_code == 200
    assert resp.json()["canonical_event_type"] == "interview_feedback_added"
    assert resp.json()["candidate_state_stage"] == "shortlisted"
