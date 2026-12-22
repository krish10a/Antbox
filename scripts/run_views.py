"""Execute contract SLA views, hand-check proofs, and >5pt WoW swing checks."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db import get_conn  # noqa: E402


def _print_table(title: str, rows: list[dict]) -> None:
    print(f"\n=== {title} ===")
    if not rows:
        print("  (no rows)")
        return
    cols = list(rows[0].keys())
    widths = {c: max(len(c), max(len(str(r[c])) for r in rows)) for c in cols}
    header = " | ".join(c.ljust(widths[c]) for c in cols)
    print(header)
    print("-+-".join("-" * widths[c] for c in cols))
    for r in rows:
        print(" | ".join(str(r[c]).ljust(widths[c]) for c in cols))


def main() -> None:
    with get_conn(autocommit=True) as conn:
        for view, label in (
            ("v_alpha_weekly_sla", "ALPHA Weekly SLA (Target >= 90% met, America/Los_Angeles)"),
            ("v_beta_weekly_sla", "BETA Weekly Retention (Target >= 90% day-90 retained, Europe/Berlin)"),
            ("v_gamma_weekly_sla", "GAMMA Weekly No-Show Rate (Target < 10%, Asia/Kolkata)"),
        ):
            rows = conn.execute(f"SELECT * FROM {view} ORDER BY week_start").fetchall()
            _print_table(label, rows)

        # Hand-checks
        alpha_hc = conn.execute(
            """
            SELECT requirement_id, role, is_pending, total_scheduled_candidates,
                   valid_candidates, late_candidates, out_of_hours_candidates,
                   conflicted_candidates, is_met
            FROM v_alpha_requirement_eval WHERE week_start = '2026-11-02' ORDER BY requirement_id
            """
        ).fetchall()
        _print_table("HAND-CHECK ALPHA (week_start = 2026-11-02)", alpha_hc)

        beta_hc = conn.execute(
            """
            SELECT deployment_id, candidate_id, start_date, day_90_date,
                   effective_end_date, sprint_score, is_retained
            FROM v_beta_deployment_eval WHERE week_start = '2026-10-12' ORDER BY deployment_id
            """
        ).fetchall()
        _print_table("HAND-CHECK BETA (week_start = 2026-10-12)", beta_hc)

        gamma_hc = conn.execute(
            """
            SELECT event_id, candidate_id, requirement_id, slot_start, attended, is_no_show, rescheduled
            FROM v_gamma_interview_eval WHERE week_start = '2026-10-26' ORDER BY slot_start, candidate_id
            """
        ).fetchall()
        _print_table("HAND-CHECK GAMMA (week_start = 2026-10-26)", gamma_hc)

        # >5pt WoW moves
        moves = conn.execute(
            """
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
            ORDER BY account, week_start
            """
        ).fetchall()
        _print_table(">5 POINT WEEK-ON-WEEK SWINGS", moves)


if __name__ == "__main__":
    main()
