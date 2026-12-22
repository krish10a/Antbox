-- AntBox FDE Deployment Desk - Hand-Check Proof Queries & >5pt WoW Swing Analysis

-- 1. ALPHA Hand-Check Candidate/Requirement List (Week of 2026-11-02, America/Los_Angeles)
-- Row count and met count must match v_alpha_weekly_sla WHERE week_start = '2026-11-02'.
SELECT
    requirement_id,
    role,
    raised_at AT TIME ZONE 'America/Los_Angeles' AS raised_la,
    deadline_at AT TIME ZONE 'America/Los_Angeles' AS deadline_la,
    is_pending,
    total_scheduled_candidates,
    valid_candidates,
    late_candidates,
    out_of_hours_candidates,
    conflicted_candidates,
    is_met
FROM v_alpha_requirement_eval
WHERE week_start = '2026-11-02'
ORDER BY requirement_id;

-- 2. BETA Hand-Check Deployment List (Week of 2026-10-12, Europe/Berlin)
-- Row count and retained count must match v_beta_weekly_sla WHERE week_start = '2026-10-12'.
SELECT
    deployment_id,
    candidate_id,
    role,
    start_date,
    day_90_date,
    effective_end_date,
    end_reason,
    sprint_score,
    is_retained
FROM v_beta_deployment_eval
WHERE week_start = '2026-10-12'
ORDER BY deployment_id;

-- 3. GAMMA Hand-Check Interview List (Week of 2026-10-26, Asia/Kolkata)
-- Row count and no_show count must match v_gamma_weekly_sla WHERE week_start = '2026-10-26'.
SELECT
    event_id,
    candidate_id,
    requirement_id,
    scheduled_at AT TIME ZONE 'Asia/Kolkata' AS scheduled_ist,
    slot_start AT TIME ZONE 'Asia/Kolkata' AS slot_ist,
    attended,
    is_no_show,
    rescheduled
FROM v_gamma_interview_eval
WHERE week_start = '2026-10-26'
ORDER BY slot_start, candidate_id;

-- 4. All >5-Point Week-on-Week Moves Across All 3 Accounts
WITH moves AS (
    SELECT 'ALPHA' AS account, week_num, week_start, sla_pct AS metric_pct, wow_delta_pts,
           met_requirements AS num, eligible_requirements AS den, 'sla_pct' AS metric_name
    FROM v_alpha_weekly_sla
    UNION ALL
    SELECT 'BETA' AS account, week_num, week_start, retention_pct AS metric_pct, wow_delta_pts,
           retained_deployments AS num, day90_cohort_size AS den, 'retention_pct' AS metric_name
    FROM v_beta_weekly_sla
    UNION ALL
    SELECT 'GAMMA' AS account, week_num, week_start, no_show_pct AS metric_pct, wow_delta_pts,
           no_show_interviews AS num, total_interviews AS den, 'no_show_pct' AS metric_name
    FROM v_gamma_weekly_sla
)
SELECT account, week_num, week_start, metric_name, metric_pct, wow_delta_pts, num, den
FROM moves
WHERE ABS(wow_delta_pts) > 5.0
ORDER BY account, week_start;
