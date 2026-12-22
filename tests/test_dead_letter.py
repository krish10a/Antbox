"""Tests for dead-letter quarantine on malformed, missing, and invalid events."""

from __future__ import annotations

from app.db import get_conn


def test_malformed_json_dead_lettered(client):
    resp = client.post(
        "/webhooks/events",
        content='{"event_id": "evt_trunc", "type": "sprint_s',
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["status"] == "dead_lettered"
    assert "invalid_json" in body["error_reason"]

    with get_conn(autocommit=True) as conn:
        row = conn.execute("SELECT * FROM dead_letter_events WHERE id = %s", (body["dead_letter_id"],)).fetchone()
        assert row is not None


def test_missing_candidate_id_dead_lettered(client):
    resp = client.post("/webhooks/events", json={
        "event_id": "evt_null_cid",
        "type": "application_received",
        "candidate_id": None,
        "account": None,
        "requirement_id": None,
        "ts": "2026-10-10T10:00:00+05:30",
        "payload": {},
    })
    assert resp.status_code == 422
    assert "missing_candidate_id" in resp.json()["error_reason"]


def test_invalid_account_dead_lettered(client):
    resp = client.post("/webhooks/events", json={
        "event_id": "evt_bad_acct",
        "type": "interview_scheduled",
        "candidate_id": "C00111",
        "account": "DELTA",
        "requirement_id": "R-DELTA-001",
        "ts": "2026-10-10T10:00:00+05:30",
        "payload": {},
    })
    assert resp.status_code == 422
    assert "invalid_account" in resp.json()["error_reason"]


def test_invalid_timestamp_dead_lettered(client):
    resp = client.post("/webhooks/events", json={
        "event_id": "evt_bad_ts",
        "type": "sprint_submitted",
        "candidate_id": "C00111",
        "account": None,
        "requirement_id": None,
        "ts": "2026-13-01T10:00:00",
        "payload": {"score": 70},
    })
    assert resp.status_code == 422
    assert "invalid_timestamp" in resp.json()["error_reason"]


def test_unknown_event_type_dead_lettered_and_deduped(client):
    bad = {
        "event_id": "evt_unknown",
        "type": "candidate_teleported",
        "candidate_id": "C00111",
        "account": "ALPHA",
        "requirement_id": None,
        "ts": "2026-10-10T10:00:00+05:30",
        "payload": {},
    }
    r1 = client.post("/webhooks/events", json=bad)
    r2 = client.post("/webhooks/events", json=bad)
    assert r1.status_code == 422 and r1.json()["duplicate"] is False
    assert r2.status_code == 422 and r2.json()["duplicate"] is True
    assert "unknown_event_type" in r1.json()["error_reason"]

    with get_conn(autocommit=True) as conn:
        cnt = conn.execute("SELECT COUNT(*) AS c FROM dead_letter_events").fetchone()["c"]
        assert cnt == 1
