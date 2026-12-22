"""Quantitatively verify the impact of account_config/*.yaml fixes against PostgreSQL data."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db import get_conn  # noqa: E402
from app.diagnostics import build_diagnostics_payload  # noqa: E402


def validate_fixed_yamls() -> dict[str, dict]:
    checks: dict[str, dict] = {}
    for name in ("alpha", "beta", "gamma"):
        cfg = yaml.safe_load((ROOT / "account_config" / f"{name}.yaml").read_text(encoding="utf-8"))
        checks[name.upper()] = cfg

    assert checks["ALPHA"]["timezone"] == "America/Los_Angeles", "ALPHA timezone must be America/Los_Angeles"
    assert checks["BETA"]["eligibility"]["min_sprint_score"] == 65, "BETA min_sprint_score must be 65"
    assert checks["GAMMA"]["messages"]["reminder_template"] == "interview_reminder_v2", (
        "GAMMA reminder_template must be approved interview_reminder_v2"
    )
    return checks


def main() -> None:
    validate_fixed_yamls()
    with get_conn(autocommit=True) as conn:
        diag = build_diagnostics_payload(conn)

    print("=== YAML CONFIG FIX ASSERTIONS: ALL PASSED ===")
    for d in diag["config_diffs"]:
        print(f"  [{d['account']}] {d['field']}: {d['before']!r} -> {d['after']!r}")

    print("\n=== QUANTITATIVE BEFORE / AFTER IMPACT (FROM POSTGRESQL) ===")
    print(json.dumps(diag["before_after"], indent=2, default=str))

    print("\n=== CONFLICTED INTERVIEWS (ACTIVE DEPLOYMENT AT ANOTHER PARTNER) ===")
    for c in diag["conflicted_interviews"]:
        print(
            f"  - {c['account']} {c['requirement_id']} | {c['candidate_id']} | "
            f"sched={c['scheduled_at']} | deployed at {c['deployed_account']} ({c['deployment_id']}, start={c['start_date']})"
        )


if __name__ == "__main__":
    main()
