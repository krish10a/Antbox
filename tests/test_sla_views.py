"""Tests for contract SQL views: v_alpha_weekly_sla, v_beta_weekly_sla, v_gamma_weekly_sla."""

from __future__ import annotations

from app.db import get_conn


def test_alpha_sla_view_enforces_hours_reschedule_and_active_deployment(client):
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO requirements (requirement_id, account, role, headcount, min_cgpa, raised_at, status)
            VALUES
              ('R-ALPHA-001', 'ALPHA', 'Backend Intern', 1, 7.5, '2026-10-12T10:00:00-07:00', 'open'),
              ('R-ALPHA-002', 'ALPHA', 'QA Intern', 1, 7.5, '2026-10-13T10:00:00-07:00', 'open')
            """
        )
        # C00004 is actively deployed at GAMMA starting 2026-10-01
        conn.execute(
            """
            INSERT INTO deployments_snapshot (deployment_id, candidate_id, account, role, start_date, end_date, sprint_score)
            VALUES ('D0001', 'C00004', 'GAMMA', 'Intern', '2026-10-01', NULL, 80)
            """
        )

    events = [
        # R-ALPHA-001: 3 valid candidates -> MET
        {"event_id": "a1", "type": "interview_scheduled", "candidate_id": "C00001", "account": "ALPHA", "requirement_id": "R-ALPHA-001",
         "ts": "2026-10-13T10:00:00-07:00", "payload": {"slot_start": "2026-10-15T10:00:00-07:00"}},
        {"event_id": "a2", "type": "interview_scheduled", "candidate_id": "C00002", "account": "ALPHA", "requirement_id": "R-ALPHA-001",
         "ts": "2026-10-13T11:00:00-07:00", "payload": {"slot_start": "2026-10-15T14:00:00-07:00"}},
        {"event_id": "a3", "type": "interview_scheduled", "candidate_id": "C00003", "account": "ALPHA", "requirement_id": "R-ALPHA-001",
         "ts": "2026-10-14T10:00:00-07:00", "payload": {"slot_start": "2026-10-16T15:00:00-07:00"}},
        # R-ALPHA-002: 1 valid, 1 active elsewhere (C00004), 1 rescheduled out of hours (C00006 -> 22:00 LA) -> MISSED
        {"event_id": "a4", "type": "interview_scheduled", "candidate_id": "C00005", "account": "ALPHA", "requirement_id": "R-ALPHA-002",
         "ts": "2026-10-14T10:00:00-07:00", "payload": {"slot_start": "2026-10-15T10:00:00-07:00"}},
        {"event_id": "a5", "type": "interview_scheduled", "candidate_id": "C00004", "account": "ALPHA", "requirement_id": "R-ALPHA-002",
         "ts": "2026-10-14T10:00:00-07:00", "payload": {"slot_start": "2026-10-15T11:00:00-07:00"}},
        {"event_id": "a6_old", "type": "interview_scheduled", "candidate_id": "C00006", "account": "ALPHA", "requirement_id": "R-ALPHA-002",
         "ts": "2026-10-14T10:00:00-07:00", "payload": {"slot_start": "2026-10-15T12:00:00-07:00"}},
        {"event_id": "a6_new", "type": "interview_scheduled", "candidate_id": "C00006", "account": "ALPHA", "requirement_id": "R-ALPHA-002",
         "ts": "2026-10-14T12:00:00-07:00", "payload": {"slot_start": "2026-10-15T22:00:00-07:00", "rescheduled": True}},
        # Anchor end-of-data past 5 business days (2026-10-25)
        {"event_id": "anchor", "type": "sprint_submitted", "candidate_id": "C09999", "account": None, "requirement_id": None,
         "ts": "2026-10-25T10:00:00-07:00", "payload": {"score": 80}},
    ]
    for e in events:
        assert client.post("/webhooks/events", json=e).status_code == 200

    with get_conn(autocommit=True) as conn:
        row = conn.execute("SELECT * FROM v_alpha_weekly_sla WHERE week_start = '2026-10-12'").fetchone()
        assert row["eligible_requirements"] == 2
        assert row["met_requirements"] == 1
        assert float(row["sla_pct"]) == 50.0


def test_alpha_pending_requirement_excluded_from_denominator(client):
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO requirements (requirement_id, account, role, headcount, min_cgpa, raised_at, status)
            VALUES ('R-ALPHA-PEND', 'ALPHA', 'Data Intern', 1, 7.5, '2026-11-26T10:00:00-08:00', 'open')
            """
        )
    # Data ends 2026-11-29; deadline is 2026-12-03 -> must be pending!
    client.post("/webhooks/events", json={
        "event_id": "end_anchor", "type": "sprint_submitted", "candidate_id": "C09998",
        "account": None, "requirement_id": None, "ts": "2026-11-29T10:00:00-08:00", "payload": {"score": 70},
    })
    with get_conn(autocommit=True) as conn:
        row = conn.execute("SELECT * FROM v_alpha_weekly_sla WHERE week_start = '2026-11-23'").fetchone()
        assert row["eligible_requirements"] == 0
        assert row["pending_requirements"] == 1
        assert row["sla_pct"] is None


def test_beta_retention_view_respects_day90_and_offboard_events(client):
    with get_conn() as conn:
        # Both start 2026-07-15 -> day 90 = 2026-10-13 (week_start = 2026-10-12)
        conn.execute(
            """
            INSERT INTO deployments_snapshot (deployment_id, candidate_id, account, role, start_date, end_date, sprint_score)
            VALUES
              ('D0101', 'C91001', 'BETA', 'Intern', '2026-07-15', NULL, 85),
              ('D0102', 'C91002', 'BETA', 'Intern', '2026-07-15', NULL, 45)
            """
        )
    # Offboard D0102 ON day 90 (2026-10-13) via v2 placement.ended -> NOT retained!
    client.post("/webhooks/events", json={
        "schema_version": 2,
        "id": "b_end_1",
        "event_type": "placement.ended",
        "occurred_at": 1791880000000,
        "data": {"candidate": {"id": "C91002"}, "account_code": "beta", "req_id": None,
                 "deployment_id": "D0102", "end_date": "2026-10-13", "reason": "performance"},
    })
    with get_conn(autocommit=True) as conn:
        row = conn.execute("SELECT * FROM v_beta_weekly_sla WHERE week_start = '2026-10-12'").fetchone()
        assert row["day90_cohort_size"] == 2
        assert row["retained_deployments"] == 1
        assert row["churned_deployments"] == 1
        assert float(row["retention_pct"]) == 50.0


def test_gamma_noshow_view_uses_latest_rescheduled_slot(client):
    events = [
        # C1 initially in week 2026-10-19, rescheduled into week 2026-10-26, and attended -> NOT a no-show in 10-26, absent from 10-19
        {"event_id": "g1_old", "type": "interview_scheduled", "candidate_id": "C00801", "account": "GAMMA", "requirement_id": "R-GAMMA-001",
         "ts": "2026-10-19T10:00:00+05:30", "payload": {"slot_start": "2026-10-21T11:00:00+05:30"}},
        {"event_id": "g1_new", "type": "interview_scheduled", "candidate_id": "C00801", "account": "GAMMA", "requirement_id": "R-GAMMA-001",
         "ts": "2026-10-22T10:00:00+05:30", "payload": {"slot_start": "2026-10-27T11:00:00+05:30", "rescheduled": True}},
        {"event_id": "g1_att", "type": "interview_attended", "candidate_id": "C00801", "account": "GAMMA", "requirement_id": "R-GAMMA-001",
         "ts": "2026-10-27T11:45:00+05:30", "payload": {}},
        # C2 scheduled in week 2026-10-26, no attended event -> NO-SHOW
        {"event_id": "g2", "type": "interview_scheduled", "candidate_id": "C00802", "account": "GAMMA", "requirement_id": "R-GAMMA-001",
         "ts": "2026-10-26T09:00:00+05:30", "payload": {"slot_start": "2026-10-28T15:00:00+05:30"}},
    ]
    for e in events:
        assert client.post("/webhooks/events", json=e).status_code == 200

    with get_conn(autocommit=True) as conn:
        w1 = conn.execute("SELECT * FROM v_gamma_weekly_sla WHERE week_start = '2026-10-19'").fetchone()
        w2 = conn.execute("SELECT * FROM v_gamma_weekly_sla WHERE week_start = '2026-10-26'").fetchone()
        assert w1["total_interviews"] == 0
        assert w2["total_interviews"] == 2
        assert w2["no_show_interviews"] == 1
        assert float(w2["no_show_pct"]) == 50.0
