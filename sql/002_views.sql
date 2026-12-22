-- AntBox FDE Deployment Desk - Contract SLA Views & Helper Functions
-- Weeks run Monday 2026-10-05 through Sunday 2026-11-29 (8 ISO weeks).

CREATE OR REPLACE FUNCTION add_business_days_tz(
    ts TIMESTAMPTZ,
    business_days INT,
    tz TEXT
) RETURNS TIMESTAMPTZ
LANGUAGE plpgsql
IMMUTABLE
AS $$
DECLARE
    local_ts TIMESTAMP := ts AT TIME ZONE tz;
    cur_date DATE := local_ts::date;
    clock_time TIME := local_ts::time;
    added INT := 0;
BEGIN
    WHILE added < business_days LOOP
        cur_date := cur_date + 1;
        IF EXTRACT(ISODOW FROM cur_date) BETWEEN 1 AND 5 THEN
            added := added + 1;
        END IF;
    END LOOP;
    RETURN (cur_date + clock_time) AT TIME ZONE tz;
END;
$$;

-- Unified deployments view combining the 2026-10-04 CSV snapshot with post-snapshot events
CREATE OR REPLACE VIEW v_deployments_unified AS
WITH dep_events AS (
    SELECT DISTINCT ON (deployment_id)
        deployment_id,
        candidate_id,
        account,
        start_date
    FROM raw_events
    WHERE canonical_event_type = 'deployed'
      AND deployment_id IS NOT NULL
      AND start_date IS NOT NULL
    ORDER BY deployment_id, occurred_at DESC, event_id DESC
),
end_events AS (
    SELECT DISTINCT ON (deployment_id)
        deployment_id,
        end_date,
        raw_payload->>'reason' AS v1_reason,
        raw_payload->'data'->>'reason' AS v2_reason
    FROM raw_events
    WHERE canonical_event_type = 'offboarded'
      AND deployment_id IS NOT NULL
    ORDER BY deployment_id, occurred_at DESC, event_id DESC
),
all_ids AS (
    SELECT deployment_id FROM deployments_snapshot
    UNION
    SELECT deployment_id FROM dep_events
)
SELECT
    a.deployment_id,
    COALESCE(s.candidate_id, d.candidate_id) AS candidate_id,
    COALESCE(s.account, d.account) AS account,
    s.role,
    COALESCE(s.start_date, d.start_date) AS start_date,
    COALESCE(e.end_date, s.end_date) AS effective_end_date,
    COALESCE(e.v1_reason, e.v2_reason) AS end_reason,
    s.sprint_score,
    CASE WHEN s.deployment_id IS NOT NULL THEN 'snapshot' ELSE 'event' END AS source
FROM all_ids a
LEFT JOIN deployments_snapshot s ON s.deployment_id = a.deployment_id
LEFT JOIN dep_events d ON d.deployment_id = a.deployment_id
LEFT JOIN end_events e ON e.deployment_id = a.deployment_id;

-- Latest schedule per (candidate_id, requirement_id) ordered by when it happened, never arrival
CREATE OR REPLACE VIEW v_latest_interviews AS
SELECT DISTINCT ON (candidate_id, requirement_id)
    event_id,
    schema_version,
    candidate_id,
    account,
    requirement_id,
    occurred_at AS scheduled_at,
    slot_start,
    slot_timezone,
    rescheduled
FROM raw_events
WHERE canonical_event_type = 'interview_scheduled'
  AND requirement_id IS NOT NULL
  AND account IS NOT NULL
ORDER BY candidate_id, requirement_id, occurred_at DESC, event_id DESC;

-- Reporting calendar: 8 weeks from Monday 2026-10-05 to Monday 2026-11-23 (covering through Sun 2026-11-29)
CREATE OR REPLACE VIEW v_reporting_weeks AS
SELECT
    w::date AS week_start,
    (w + INTERVAL '6 days')::date AS week_end,
    ROW_NUMBER() OVER (ORDER BY w)::int AS week_num
FROM generate_series('2026-10-05'::date, '2026-11-23'::date, '7 days'::interval) AS w;

-- ALPHA requirement-level evaluation view (used by SLA view & hand-check proofs)
CREATE OR REPLACE VIEW v_alpha_requirement_eval AS
WITH data_end AS (
    SELECT MAX(occurred_at) AS max_ts FROM raw_events
),
req_base AS (
    SELECT
        r.requirement_id,
        r.role,
        r.headcount,
        r.min_cgpa,
        r.raised_at,
        date_trunc('week', r.raised_at AT TIME ZONE 'America/Los_Angeles')::date AS week_start,
        add_business_days_tz(r.raised_at, 5, 'America/Los_Angeles') AS deadline_at,
        (SELECT max_ts FROM data_end) AS data_end_at
    FROM requirements r
    WHERE r.account = 'ALPHA'
),
qualifying_interviews AS (
    SELECT
        rb.requirement_id,
        li.candidate_id,
        li.event_id,
        li.scheduled_at,
        li.slot_start,
        (li.scheduled_at <= rb.deadline_at) AS on_time,
        (
            EXTRACT(ISODOW FROM (li.slot_start AT TIME ZONE 'America/Los_Angeles')) BETWEEN 1 AND 5
            AND (li.slot_start AT TIME ZONE 'America/Los_Angeles')::time >= TIME '09:00'
            AND (li.slot_start AT TIME ZONE 'America/Los_Angeles')::time <  TIME '17:00'
        ) AS in_hours,
        EXISTS (
            SELECT 1
            FROM v_deployments_unified d
            WHERE d.candidate_id = li.candidate_id
              AND d.account <> 'ALPHA'
              AND d.start_date <= (li.scheduled_at AT TIME ZONE 'America/Los_Angeles')::date
              AND (d.effective_end_date IS NULL OR d.effective_end_date > (li.scheduled_at AT TIME ZONE 'America/Los_Angeles')::date)
        ) AS active_elsewhere
    FROM req_base rb
    JOIN v_latest_interviews li
      ON li.requirement_id = rb.requirement_id
     AND li.account = 'ALPHA'
     AND li.slot_start IS NOT NULL
)
SELECT
    rb.requirement_id,
    rb.role,
    rb.week_start,
    rb.raised_at,
    rb.deadline_at,
    (rb.deadline_at > rb.data_end_at) AS is_pending,
    COUNT(DISTINCT qi.candidate_id) AS total_scheduled_candidates,
    COUNT(DISTINCT qi.candidate_id) FILTER (WHERE qi.on_time AND qi.in_hours AND NOT qi.active_elsewhere) AS valid_candidates,
    COUNT(DISTINCT qi.candidate_id) FILTER (WHERE NOT qi.on_time) AS late_candidates,
    COUNT(DISTINCT qi.candidate_id) FILTER (WHERE NOT qi.in_hours) AS out_of_hours_candidates,
    COUNT(DISTINCT qi.candidate_id) FILTER (WHERE qi.active_elsewhere) AS conflicted_candidates,
    CASE
        WHEN rb.deadline_at > rb.data_end_at THEN NULL
        ELSE (COUNT(DISTINCT qi.candidate_id) FILTER (WHERE qi.on_time AND qi.in_hours AND NOT qi.active_elsewhere) >= 3)
    END AS is_met
FROM req_base rb
LEFT JOIN qualifying_interviews qi ON qi.requirement_id = rb.requirement_id
GROUP BY rb.requirement_id, rb.role, rb.week_start, rb.raised_at, rb.deadline_at, rb.data_end_at;

-- 1. ALPHA Weekly SLA: met requirements / non-pending requirements raised that week (America/Los_Angeles)
CREATE OR REPLACE VIEW v_alpha_weekly_sla AS
SELECT
    rw.week_num,
    rw.week_start,
    rw.week_end,
    COUNT(ae.requirement_id) FILTER (WHERE NOT ae.is_pending) AS eligible_requirements,
    COUNT(ae.requirement_id) FILTER (WHERE ae.is_pending) AS pending_requirements,
    COUNT(ae.requirement_id) FILTER (WHERE ae.is_met IS TRUE) AS met_requirements,
    CASE
        WHEN COUNT(ae.requirement_id) FILTER (WHERE NOT ae.is_pending) = 0 THEN NULL
        ELSE ROUND(
            100.0 * COUNT(ae.requirement_id) FILTER (WHERE ae.is_met IS TRUE)
            / COUNT(ae.requirement_id) FILTER (WHERE NOT ae.is_pending),
            2
        )
    END AS sla_pct,
    90.0::numeric(5,2) AS target_pct,
    ROUND(
        100.0 * COUNT(ae.requirement_id) FILTER (WHERE ae.is_met IS TRUE)
        / NULLIF(COUNT(ae.requirement_id) FILTER (WHERE NOT ae.is_pending), 0)
        - LAG(
            100.0 * COUNT(ae.requirement_id) FILTER (WHERE ae.is_met IS TRUE)
            / NULLIF(COUNT(ae.requirement_id) FILTER (WHERE NOT ae.is_pending), 0)
        ) OVER (ORDER BY rw.week_start),
        2
    ) AS wow_delta_pts
FROM v_reporting_weeks rw
LEFT JOIN v_alpha_requirement_eval ae ON ae.week_start = rw.week_start
GROUP BY rw.week_num, rw.week_start, rw.week_end
ORDER BY rw.week_start;

-- 2. BETA Weekly SLA: retained deployments / deployments whose day 90 falls in that week (Europe/Berlin)
CREATE OR REPLACE VIEW v_beta_deployment_eval AS
SELECT
    d.deployment_id,
    d.candidate_id,
    d.role,
    d.start_date,
    (d.start_date + 90) AS day_90_date,
    date_trunc('week', (d.start_date + 90)::timestamp)::date AS week_start,
    d.effective_end_date,
    d.end_reason,
    d.sprint_score,
    (d.effective_end_date IS NULL OR d.effective_end_date > (d.start_date + 90)) AS is_retained
FROM v_deployments_unified d
WHERE d.account = 'BETA';

CREATE OR REPLACE VIEW v_beta_weekly_sla AS
SELECT
    rw.week_num,
    rw.week_start,
    rw.week_end,
    COUNT(be.deployment_id) AS day90_cohort_size,
    COUNT(be.deployment_id) FILTER (WHERE be.is_retained) AS retained_deployments,
    COUNT(be.deployment_id) FILTER (WHERE NOT be.is_retained) AS churned_deployments,
    CASE
        WHEN COUNT(be.deployment_id) = 0 THEN NULL
        ELSE ROUND(
            100.0 * COUNT(be.deployment_id) FILTER (WHERE be.is_retained)
            / COUNT(be.deployment_id),
            2
        )
    END AS retention_pct,
    90.0::numeric(5,2) AS target_pct,
    ROUND(
        100.0 * COUNT(be.deployment_id) FILTER (WHERE be.is_retained)
        / NULLIF(COUNT(be.deployment_id), 0)
        - LAG(
            100.0 * COUNT(be.deployment_id) FILTER (WHERE be.is_retained)
            / NULLIF(COUNT(be.deployment_id), 0)
        ) OVER (ORDER BY rw.week_start),
        2
    ) AS wow_delta_pts
FROM v_reporting_weeks rw
LEFT JOIN v_beta_deployment_eval be ON be.week_start = rw.week_start
GROUP BY rw.week_num, rw.week_start, rw.week_end
ORDER BY rw.week_start;

-- 3. GAMMA Weekly SLA: no-shows / interviews whose latest slot started that week (Asia/Kolkata)
CREATE OR REPLACE VIEW v_gamma_interview_eval AS
WITH attended AS (
    SELECT DISTINCT candidate_id, requirement_id
    FROM raw_events
    WHERE canonical_event_type = 'interview_attended'
      AND account = 'GAMMA'
      AND requirement_id IS NOT NULL
)
SELECT
    li.event_id,
    li.candidate_id,
    li.requirement_id,
    li.scheduled_at,
    li.slot_start,
    date_trunc('week', li.slot_start AT TIME ZONE 'Asia/Kolkata')::date AS week_start,
    (att.candidate_id IS NOT NULL) AS attended,
    (att.candidate_id IS NULL) AS is_no_show,
    li.rescheduled
FROM v_latest_interviews li
LEFT JOIN attended att
  ON att.candidate_id = li.candidate_id
 AND att.requirement_id = li.requirement_id
WHERE li.account = 'GAMMA'
  AND li.slot_start IS NOT NULL;

CREATE OR REPLACE VIEW v_gamma_weekly_sla AS
SELECT
    rw.week_num,
    rw.week_start,
    rw.week_end,
    COUNT(ge.event_id) AS total_interviews,
    COUNT(ge.event_id) FILTER (WHERE ge.attended) AS attended_interviews,
    COUNT(ge.event_id) FILTER (WHERE ge.is_no_show) AS no_show_interviews,
    CASE
        WHEN COUNT(ge.event_id) = 0 THEN NULL
        ELSE ROUND(
            100.0 * COUNT(ge.event_id) FILTER (WHERE ge.is_no_show)
            / COUNT(ge.event_id),
            2
        )
    END AS no_show_pct,
    10.0::numeric(5,2) AS target_max_pct,
    ROUND(
        100.0 * COUNT(ge.event_id) FILTER (WHERE ge.is_no_show)
        / NULLIF(COUNT(ge.event_id), 0)
        - LAG(
            100.0 * COUNT(ge.event_id) FILTER (WHERE ge.is_no_show)
            / NULLIF(COUNT(ge.event_id), 0)
        ) OVER (ORDER BY rw.week_start),
        2
    ) AS wow_delta_pts
FROM v_reporting_weeks rw
LEFT JOIN v_gamma_interview_eval ge ON ge.week_start = rw.week_start
GROUP BY rw.week_num, rw.week_start, rw.week_end
ORDER BY rw.week_start;
