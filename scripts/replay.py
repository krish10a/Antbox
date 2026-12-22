"""Replay the AntBox data pack strictly over HTTP into POST /webhooks/events.

Static reference tables (requirements.csv, deployments.csv, messages.jsonl,
agent_traces.jsonl) are loaded idempotently into PostgreSQL, while ALL event
lines from events/*.jsonl are sent via HTTP POST to /webhooks/events.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parent.parent
PACK_DIR = ROOT / "data" / "pack"
sys.path.insert(0, str(ROOT))

from app.db import get_conn  # noqa: E402


def _parse_dt(val: str) -> datetime:
    dt = datetime.fromisoformat(val.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def load_reference_tables(pack_dir: Path = PACK_DIR) -> dict[str, int]:
    counts: dict[str, int] = {}
    with get_conn() as conn:
        # requirements.csv
        with (pack_dir / "requirements.csv").open("r", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        for r in rows:
            conn.execute(
                """
                INSERT INTO requirements (requirement_id, account, role, headcount, min_cgpa, raised_at, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (requirement_id) DO UPDATE SET
                    account = EXCLUDED.account,
                    role = EXCLUDED.role,
                    headcount = EXCLUDED.headcount,
                    min_cgpa = EXCLUDED.min_cgpa,
                    raised_at = EXCLUDED.raised_at,
                    status = EXCLUDED.status
                """,
                (
                    r["requirement_id"],
                    r["account"].upper(),
                    r["role"],
                    int(r["headcount"]),
                    float(r["min_cgpa"]),
                    _parse_dt(r["raised_at"]),
                    r["status"],
                ),
            )
        counts["requirements"] = len(rows)

        # deployments.csv
        with (pack_dir / "deployments.csv").open("r", encoding="utf-8", newline="") as fh:
            drows = list(csv.DictReader(fh))
        for d in drows:
            conn.execute(
                """
                INSERT INTO deployments_snapshot (deployment_id, candidate_id, account, role, start_date, end_date, sprint_score)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (deployment_id) DO UPDATE SET
                    candidate_id = EXCLUDED.candidate_id,
                    account = EXCLUDED.account,
                    role = EXCLUDED.role,
                    start_date = EXCLUDED.start_date,
                    end_date = EXCLUDED.end_date,
                    sprint_score = EXCLUDED.sprint_score
                """,
                (
                    d["deployment_id"],
                    d["candidate_id"],
                    d["account"].upper(),
                    d.get("role") or None,
                    date.fromisoformat(d["start_date"]),
                    date.fromisoformat(d["end_date"]) if d.get("end_date") else None,
                    int(d["sprint_score"]) if d.get("sprint_score") else None,
                ),
            )
        counts["deployments_snapshot"] = len(drows)

        # messages.jsonl
        mcount = 0
        with (pack_dir / "messages.jsonl").open("r", encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if not s:
                    continue
                m = json.loads(s)
                conn.execute(
                    """
                    INSERT INTO messages (
                        message_id, channel, recipient_type, recipient_id, account,
                        requirement_id, template, sent_at, recipient_timezone,
                        delivery_status, error
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (message_id) DO UPDATE SET
                        delivery_status = EXCLUDED.delivery_status,
                        error = EXCLUDED.error,
                        template = EXCLUDED.template,
                        sent_at = EXCLUDED.sent_at
                    """,
                    (
                        m["message_id"],
                        m["channel"],
                        m["recipient_type"],
                        m["recipient_id"],
                        m["account"].upper(),
                        m.get("requirement_id"),
                        m["template"],
                        _parse_dt(m["sent_at"]),
                        m["recipient_timezone"],
                        m["delivery_status"],
                        m.get("error"),
                    ),
                )
                mcount += 1
        counts["messages"] = mcount

        # agent_traces.jsonl
        tcount = 0
        with (pack_dir / "agent_traces.jsonl").open("r", encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if not s:
                    continue
                t = json.loads(s)
                conn.execute(
                    """
                    INSERT INTO agent_traces (
                        run_id, started_at, account, requirement_id, model,
                        input_json, tool_calls, final_output, latency_ms, tokens_json
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (run_id) DO NOTHING
                    """,
                    (
                        t["run_id"],
                        _parse_dt(t["started_at"]),
                        t["account"].upper(),
                        t["requirement_id"],
                        t["model"],
                        Jsonb(t["input"]),
                        Jsonb(t["tool_calls"]),
                        Jsonb(t["final"]),
                        int(t["latency_ms"]),
                        Jsonb(t["tokens"]),
                    ),
                )
                tcount += 1
        counts["agent_traces"] = tcount

    return counts


def snapshot_db_fingerprint() -> dict:
    with get_conn(autocommit=True) as conn:
        raw_cnt = conn.execute("SELECT COUNT(*) AS c FROM raw_events").fetchone()["c"]
        dl_cnt = conn.execute("SELECT COUNT(*) AS c FROM dead_letter_events").fetchone()["c"]
        st_rows = conn.execute(
            """
            SELECT candidate_id, account_scope, requirement_scope, current_stage,
                   stage_rank, stage_occurred_at::text, last_event_id, last_event_at::text, sprint_score
            FROM candidate_state
            ORDER BY candidate_id, account_scope, requirement_scope
            """
        ).fetchall()
        raw_ids = [
            r["event_id"]
            for r in conn.execute("SELECT event_id FROM raw_events ORDER BY event_id").fetchall()
        ]
    import hashlib

    state_hash = hashlib.sha256(
        json.dumps(st_rows, sort_keys=True).encode("utf-8")
    ).hexdigest()
    raw_hash = hashlib.sha256(
        json.dumps(raw_ids).encode("utf-8")
    ).hexdigest()
    return {
        "raw_events": raw_cnt,
        "dead_letter_events": dl_cnt,
        "candidate_state_rows": len(st_rows),
        "raw_events_hash": raw_hash,
        "candidate_state_hash": state_hash,
    }


def replay_events_http(base_url: str, shuffle: bool = False, seed: int = 42, pack_dir: Path = PACK_DIR) -> dict:
    files = sorted((pack_dir / "events").glob("*.jsonl"))
    lines: list[tuple[str, str]] = []
    for f in files:
        with f.open("r", encoding="utf-8") as fh:
            for raw in fh:
                s = raw.strip()
                if s:
                    lines.append((f.name, s))

    if shuffle:
        rng = random.Random(seed)
        rng.shuffle(lines)

    endpoint = f"{base_url.rstrip('/')}/webhooks/events"
    stats = {
        "total_sent": len(lines),
        "ingested": 0,
        "duplicate": 0,
        "dead_lettered": 0,
        "other_errors": 0,
    }

    t0 = time.perf_counter()
    with httpx.Client(timeout=30.0) as client:
        for fname, raw_line in lines:
            resp = client.post(
                endpoint,
                content=raw_line.encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "X-Source-File": fname,
                },
            )
            if resp.status_code in (200, 201):
                body = resp.json()
                if body.get("duplicate"):
                    stats["duplicate"] += 1
                else:
                    stats["ingested"] += 1
            elif resp.status_code == 422:
                stats["dead_lettered"] += 1
            else:
                stats["other_errors"] += 1
                print(f"UNEXPECTED {resp.status_code} on {fname}: {resp.text[:200]}")
    stats["elapsed_s"] = round(time.perf_counter() - t0, 2)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay AntBox pack into FastAPI webhook")
    parser.add_argument("--url", default="http://localhost:8000", help="FastAPI base URL")
    parser.add_argument("--pack-dir", default=str(PACK_DIR), help="Path to unzipped antbox_fde_pack directory")
    parser.add_argument("--shuffle", action="store_true", help="Shuffle event order before replay")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for --shuffle")
    parser.add_argument("--skip-ref", action="store_true", help="Skip loading reference CSV/JSONL tables")
    parser.add_argument("--verify-idempotency", action="store_true", help="Run twice (2nd shuffled) and assert identical DB state")
    args = parser.parse_args()
    pack_dir = Path(args.pack_dir).resolve()
    if not pack_dir.exists():
        raise SystemExit(f"Pack directory not found: {pack_dir}")

    if not args.skip_ref:
        ref = load_reference_tables(pack_dir=pack_dir)
        print("Loaded reference tables:", json.dumps(ref))

    if args.verify_idempotency:
        print("\n--- PASS 1: Arrival order ---")
        s1 = replay_events_http(args.url, shuffle=False, pack_dir=pack_dir)
        fp1 = snapshot_db_fingerprint()
        print("Pass 1 stats:", json.dumps(s1))
        print("Pass 1 fingerprint:", json.dumps(fp1))

        print("\n--- PASS 2: Shuffled order (seed=%d) ---" % args.seed)
        s2 = replay_events_http(args.url, shuffle=True, seed=args.seed, pack_dir=pack_dir)
        fp2 = snapshot_db_fingerprint()
        print("Pass 2 stats:", json.dumps(s2))
        print("Pass 2 fingerprint:", json.dumps(fp2))

        assert fp1 == fp2, f"IDEMPOTENCY FAILED!\nPass1={fp1}\nPass2={fp2}"
        print("\nIDEMPOTENCY CHECK PASSED: raw_events, dead_letter_events, and candidate_state are 100% identical.")
    else:
        s = replay_events_http(args.url, shuffle=args.shuffle, seed=args.seed, pack_dir=pack_dir)
        fp = snapshot_db_fingerprint()
        print(f"Replay ({'shuffled' if args.shuffle else 'ordered'}) stats:", json.dumps(s))
        print("DB fingerprint:", json.dumps(fp))


if __name__ == "__main__":
    main()
