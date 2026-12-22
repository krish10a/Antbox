"""Real evaluation suite for AntBox Deployment Desk -> docs/eval_results.json.

Runs:
1. Full pytest breakdown by test file (pass/fail + runtime).
2. Database row counts, schema v1/v2 split, and deterministic state SHA-256 fingerprint.
3. Dead-letter quarantine breakdown by error reason.
4. Grounding guardrail eval (deterministic pass, altered number catch, invented ID catch,
   invented date catch, fallback-chain trigger).
5. Live LLM smoke eval (3 calls if GEMINI_API_KEY or NVIDIA_API_KEY is set in .env).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app.db import get_conn  # noqa: E402
from app.digest import (  # noqa: E402
    GroundingViolationError,
    build_daily_digest,
    compute_digest_facts,
    render_deterministic_summary,
    verify_digest_grounding,
)

OUT_PATH = ROOT / "docs" / "eval_results.json"


def run_pytest_eval() -> dict:
    t0 = time.perf_counter()
    res = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "-v", "--durations=5", "--tb=no"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        env={**os.environ, "DATABASE_URL": "postgresql://antbox:antbox@localhost:5432/antbox"},
    )
    elapsed_s = round(time.perf_counter() - t0, 2)
    by_file: dict[str, dict[str, int]] = {}
    for line in res.stdout.splitlines():
        m = re.match(r"^(tests/[^:]+\.py)::[^\s]+\s+(PASSED|FAILED|ERROR|SKIPPED)", line)
        if m:
            fname, status = m.group(1), m.group(2)
            by_file.setdefault(fname, {"passed": 0, "failed": 0, "skipped": 0})
            if status == "PASSED":
                by_file[fname]["passed"] += 1
            elif status == "SKIPPED":
                by_file[fname]["skipped"] += 1
            else:
                by_file[fname]["failed"] += 1

    total_passed = sum(v["passed"] for v in by_file.values())
    total_failed = sum(v["failed"] for v in by_file.values())
    return {
        "exit_code": res.returncode,
        "total_passed": total_passed,
        "total_failed": total_failed,
        "duration_s": elapsed_s,
        "by_file": by_file,
    }


def collect_db_metrics() -> dict:
    # Always inspect local verified Postgres for canonical pack metrics if available, else env DATABASE_URL
    local_url = "postgresql://antbox:antbox@localhost:5432/antbox"
    old_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = local_url
    try:
        import app.db as app_db
        if app_db._pool is not None:
            app_db._pool.close()
            app_db._pool = None
        with get_conn(autocommit=True) as conn:
            raw_cnt = conn.execute("SELECT COUNT(*) AS c FROM raw_events").fetchone()["c"]
            dl_cnt = conn.execute("SELECT COUNT(*) AS c FROM dead_letter_events").fetchone()["c"]
            schema_split = {
                r["schema_version"]: r["cnt"]
                for r in conn.execute("SELECT schema_version, COUNT(*) AS cnt FROM raw_events GROUP BY 1").fetchall()
            }
            dl_by_cat = {
                r["cat"]: r["cnt"]
                for r in conn.execute(
                    "SELECT split_part(error_reason, ':', 1) AS cat, COUNT(*) AS cnt FROM dead_letter_events GROUP BY 1 ORDER BY cnt DESC"
                ).fetchall()
            }
            raw_ids = [r["event_id"] for r in conn.execute("SELECT event_id FROM raw_events ORDER BY event_id").fetchall()]
            st_rows = conn.execute(
                """
                SELECT candidate_id, account_scope, requirement_scope, current_stage,
                       stage_rank, stage_occurred_at::text, last_event_id, last_event_at::text, sprint_score
                FROM candidate_state
                ORDER BY candidate_id, account_scope, requirement_scope
                """
            ).fetchall()
            raw_hash = hashlib.sha256(json.dumps(raw_ids).encode("utf-8")).hexdigest()
            state_hash = hashlib.sha256(json.dumps(st_rows, sort_keys=True).encode("utf-8")).hexdigest()
            facts = compute_digest_facts(conn)
            return {
                "raw_events": raw_cnt,
                "schema_split": schema_split,
                "dead_letter_events": dl_cnt,
                "dead_letter_by_category": dl_by_cat,
                "candidate_state_rows": len(st_rows),
                "raw_events_hash": raw_hash,
                "candidate_state_hash": state_hash,
                "digest_counts": facts["counts"],
                "_facts": facts,
            }
    finally:
        if old_url is not None:
            os.environ["DATABASE_URL"] = old_url


def run_guardrail_eval(facts: dict) -> dict:
    checks: dict[str, bool] = {}

    # 1. Deterministic pass
    det = render_deterministic_summary(facts)
    verify_digest_grounding(det, facts)
    checks["deterministic_passes_grounding"] = True

    # 2. Altered number catch
    try:
        verify_digest_grounding(f"As of {facts['as_of_date']}, 99999 candidates are stuck >48 working hours.", facts)
        checks["catches_altered_number"] = False
    except GroundingViolationError:
        checks["catches_altered_number"] = True

    # 3. Invented ID catch
    try:
        verify_digest_grounding(f"As of {facts['as_of_date']}, C99999 was stuck on ALPHA.", facts)
        checks["catches_invented_id"] = False
    except GroundingViolationError:
        checks["catches_invented_id"] = True

    # 4. Invented date catch
    try:
        verify_digest_grounding("On 2029-12-31, ALPHA had 0 stuck records.", facts)
        checks["catches_invented_date"] = False
    except GroundingViolationError:
        checks["catches_invented_date"] = True

    # 5. Fallback chain trigger (Gemini fails -> NVIDIA NIM succeeds)
    with patch("app.digest._call_gemini", side_effect=RuntimeError("simulated timeout")), \
         patch("app.digest._call_nvidia_nim", return_value=det):
        out = build_daily_digest(facts, use_llm=True, bypass_cache=True)
        checks["fallback_gemini_to_nvidia_nim"] = (out["provider"] == "nvidia_nim" and out["db_grounded"] is True)

    return {
        "passed": sum(1 for v in checks.values() if v),
        "total": len(checks),
        "checks": checks,
    }


def run_live_llm_eval(facts: dict) -> dict:
    has_gemini = bool(os.getenv("GEMINI_API_KEY", "").strip())
    has_nvidia = bool(os.getenv("NVIDIA_API_KEY", "").strip())
    if not (has_gemini or has_nvidia):
        return {"status": "skipped (no key in local .env)", "calls": []}

    calls = []
    grounded_ok = 0
    for idx in range(3):
        t0 = time.perf_counter()
        d = build_daily_digest(facts, use_llm=True, bypass_cache=True)
        latency_ms = int((time.perf_counter() - t0) * 1000)
        ok = bool(d.get("grounded") and d.get("db_grounded"))
        if ok:
            grounded_ok += 1
        calls.append({
            "run": idx + 1,
            "provider": d["provider"],
            "latency_ms": latency_ms,
            "grounded": ok,
            "fallback_notes": d["fallback_notes"],
        })
    return {
        "status": "completed",
        "gemini_model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        "nvidia_model": os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b"),
        "grounding_pass_rate": f"{grounded_ok}/3",
        "calls": calls,
    }


def main() -> None:
    print("1/4 Collecting DB metrics & SHA-256 fingerprint...", flush=True)
    dbm = collect_db_metrics()
    facts = dbm.pop("_facts")

    print("2/4 Running grounding guardrail evals...", flush=True)
    guard = run_guardrail_eval(facts)

    print("3/4 Running live LLM smoke eval (3 calls)...", flush=True)
    live_llm = run_live_llm_eval(facts)

    print("4/4 Running full pytest suite...", flush=True)
    pytest_res = run_pytest_eval()

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "pytest": pytest_res,
        "idempotency_and_data": dbm,
        "grounding_guardrail_eval": guard,
        "live_llm_eval": live_llm,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH}")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
