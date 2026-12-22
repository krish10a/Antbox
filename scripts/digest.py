"""CLI entrypoint to generate the AntBox DB-grounded Daily Ops Digest."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db import get_conn  # noqa: E402
from app.digest import build_daily_digest, compute_digest_facts  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Run AntBox Daily Ops Digest")
    parser.add_argument("--no-llm", action="store_true", help="Disable LLM calls; render deterministically from Postgres")
    parser.add_argument("--json", action="store_true", help="Print full JSON payload")
    args = parser.parse_args()

    with get_conn(autocommit=True) as conn:
        facts = compute_digest_facts(conn)
    digest = build_daily_digest(facts, use_llm=not args.no_llm)

    if args.json:
        print(json.dumps(digest, indent=2, default=str))
        return

    print(f"=== AntBox Daily Ops Digest [{digest['provider'].upper()} | DB-GROUNDED: {digest['db_grounded']}] ===")
    print(digest["summary"])
    print(f"\nRule (stuck): {digest['working_hours_rule']}")
    print(f"Rule (messages): {digest['message_hours_rule']}")
    if digest["dual_account_candidates"]:
        print("\nSample Dual-Account / Active-Deployment Candidates:")
        for d in digest["dual_account_candidates"][:8]:
            flag = " [ACTIVE DEPLOYMENT]" if d["has_active_deployment"] else ""
            print(f"  - {d['candidate_id']}: {', '.join(d['details'])}{flag}")
    if digest["off_hours_messages_sample"]:
        print("\nSample Off-Hours Messages:")
        for m in digest["off_hours_messages_sample"][:8]:
            print(
                f"  - {m['message_id']} ({m['account']} -> {m['recipient_type']} {m['recipient_id']}): "
                f"{m['sent_local']} [{m['recipient_timezone']}] ({m['delivery_status']})"
            )


if __name__ == "__main__":
    main()
