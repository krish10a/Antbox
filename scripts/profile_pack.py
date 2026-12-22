"""Deep forensic profiler for the AntBox FDE data pack.

Inspects events/*.jsonl, requirements.csv, deployments.csv, messages.jsonl,
agent_traces.jsonl, and account_config/*.yaml, and writes a complete ground-truth
forensic summary to data/forensics_summary.json.
"""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml

PACK_DIR = Path(__file__).resolve().parent.parent / "data" / "pack"
OUT_PATH = Path(__file__).resolve().parent.parent / "data" / "forensics_summary.json"


def inspect_events() -> dict[str, Any]:
    events_dir = PACK_DIR / "events"
    files = sorted(events_dir.glob("*.jsonl"))
    total_lines = 0
    bad_json: list[dict[str, Any]] = []
    schema_versions: Counter[str] = Counter()
    keys_by_schema: dict[str, set[str]] = defaultdict(set)
    event_types: Counter[str] = Counter()
    accounts: Counter[str] = Counter()
    event_id_counts: Counter[str] = Counter()
    null_or_missing_id: list[dict[str, Any]] = []
    sample_by_schema: dict[str, list[dict[str, Any]]] = defaultdict(list)
    sample_by_type: dict[str, dict[str, Any]] = {}
    anomalies: list[dict[str, Any]] = []
    timestamp_formats: Counter[str] = Counter()
    out_of_order_count = 0
    prev_ts: datetime | None = None
    missing_fields: Counter[str] = Counter()
    all_parsed: list[dict[str, Any]] = []

    for f in files:
        arrival_day = f.stem
        with f.open("r", encoding="utf-8") as fh:
            for lineno, raw_line in enumerate(fh, start=1):
                line = raw_line.strip()
                if not line:
                    continue
                total_lines += 1
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as exc:
                    bad_json.append(
                        {"file": f.name, "line": lineno, "error": str(exc), "raw": line[:300]}
                    )
                    continue
                if not isinstance(obj, dict):
                    bad_json.append(
                        {"file": f.name, "line": lineno, "error": "not_an_object", "raw": line[:300]}
                    )
                    continue

                sv = str(obj.get("schema_version") or obj.get("v") or ("v2" if "evt_id" in obj or "ts_ms" in obj or "happened_at_ms" in obj else "v1"))
                schema_versions[sv] += 1
                keys_by_schema[sv].update(obj.keys())
                if len(sample_by_schema[sv]) < 5:
                    sample_by_schema[sv].append({"file": f.name, "line": lineno, "obj": obj})

                etype = obj.get("event_type") or obj.get("type") or obj.get("kind") or "<MISSING>"
                event_types[str(etype)] += 1
                if str(etype) not in sample_by_type:
                    sample_by_type[str(etype)] = {"file": f.name, "line": lineno, "obj": obj}

                acct = obj.get("account") or obj.get("account_id") or obj.get("partner") or "<MISSING>"
                accounts[str(acct)] += 1

                eid = obj.get("event_id") or obj.get("id") or obj.get("evt_id")
                if not eid:
                    null_or_missing_id.append({"file": f.name, "line": lineno, "obj": obj})
                else:
                    event_id_counts[str(eid)] += 1

                # Inspect timestamp fields
                ts_val = None
                for k in ("occurred_at", "timestamp", "ts", "ts_ms", "event_ts", "happened_at", "created_at", "at"):
                    if k in obj and obj[k] is not None:
                        ts_val = (k, obj[k])
                        break
                if ts_val is None:
                    missing_fields["timestamp"] += 1
                else:
                    k, v = ts_val
                    timestamp_formats[f"{k}:{type(v).__name__}"] += 1
                    try:
                        if isinstance(v, (int, float)):
                            dt = datetime.fromtimestamp(v / 1000.0 if v > 1e11 else v, tz=timezone.utc)
                        else:
                            dt = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
                            if dt.tzinfo is None:
                                dt = dt.replace(tzinfo=timezone.utc)
                        if prev_ts is not None and dt < prev_ts:
                            out_of_order_count += 1
                        prev_ts = dt
                    except Exception as exc:
                        anomalies.append(
                            {"kind": "invalid_timestamp", "file": f.name, "line": lineno, "field": k, "value": v, "error": str(exc)}
                        )

                all_parsed.append({"_file": f.name, "_line": lineno, "_arrival_day": arrival_day, **obj})

    dup_event_ids = {k: v for k, v in event_id_counts.items() if v > 1}
    return {
        "file_count": len(files),
        "first_file": files[0].name if files else None,
        "last_file": files[-1].name if files else None,
        "total_lines": total_lines,
        "parsed_count": len(all_parsed),
        "bad_json_count": len(bad_json),
        "bad_json_samples": bad_json[:10],
        "schema_versions": dict(schema_versions),
        "keys_by_schema": {k: sorted(v) for k, v in keys_by_schema.items()},
        "event_types": dict(event_types),
        "accounts": dict(accounts),
        "unique_event_ids": len(event_id_counts),
        "duplicate_event_id_count": len(dup_event_ids),
        "duplicate_event_extra_rows": sum(v - 1 for v in dup_event_ids.values()),
        "duplicate_event_id_samples": dict(list(dup_event_ids.items())[:15]),
        "null_or_missing_id_count": len(null_or_missing_id),
        "null_or_missing_id_samples": null_or_missing_id[:10],
        "timestamp_formats": dict(timestamp_formats),
        "out_of_order_arrival_transitions": out_of_order_count,
        "missing_fields": dict(missing_fields),
        "anomalies_count": len(anomalies),
        "anomalies_samples": anomalies[:20],
        "sample_by_schema": {k: v for k, v in sample_by_schema.items()},
        "sample_by_type": sample_by_type,
    }


def inspect_csv(name: str) -> dict[str, Any]:
    path = PACK_DIR / name
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
        cols = reader.fieldnames or []
    nulls = Counter()
    for r in rows:
        for c in cols:
            if r.get(c) in (None, "", "null", "NULL", "None"):
                nulls[c] += 1
    return {
        "row_count": len(rows),
        "columns": cols,
        "null_counts": dict(nulls),
        "sample_rows": rows[:5],
        "accounts": dict(Counter(r.get("account") or r.get("account_id") or r.get("partner") or "?" for r in rows)),
    }


def inspect_jsonl(name: str) -> dict[str, Any]:
    path = PACK_DIR / name
    rows = []
    bad = 0
    all_keys: set[str] = set()
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                rows.append(obj)
                if isinstance(obj, dict):
                    all_keys.update(obj.keys())
            except json.JSONDecodeError:
                bad += 1
    return {
        "row_count": len(rows),
        "bad_json_count": bad,
        "keys": sorted(all_keys),
        "sample_rows": rows[:5],
    }


def inspect_messages_deep() -> dict[str, Any]:
    path = PACK_DIR / "messages.jsonl"
    channels = Counter()
    templates = Counter()
    statuses = Counter()
    errors = Counter()
    accounts = Counter()
    tzs = Counter()
    by_acct_tpl_status = Counter()
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            m = json.loads(line)
            ch = m.get("channel")
            tpl = m.get("template")
            st = m.get("status")
            err = m.get("error") or m.get("error_code") or m.get("failure_reason") or ""
            acct = m.get("account") or m.get("account_id")
            tz = m.get("recipient_tz") or m.get("timezone") or m.get("tz")
            channels[str(ch)] += 1
            templates[str(tpl)] += 1
            statuses[str(st)] += 1
            if err:
                errors[str(err)] += 1
            accounts[str(acct)] += 1
            tzs[str(tz)] += 1
            by_acct_tpl_status[f"{acct}|{tpl}|{st}"] += 1
    return {
        "channels": dict(channels),
        "templates": dict(templates),
        "statuses": dict(statuses),
        "errors": dict(errors),
        "accounts": dict(accounts),
        "timezones": dict(tzs),
        "by_acct_tpl_status": dict(by_acct_tpl_status),
    }


def inspect_traces_deep() -> dict[str, Any]:
    path = PACK_DIR / "agent_traces.jsonl"
    accounts = Counter()
    statuses = Counter()
    tools = Counter()
    errors = Counter()
    anomalies = []
    sample_errors = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            t = json.loads(line)
            acct = t.get("account") or t.get("account_id")
            accounts[str(acct)] += 1
            statuses[str(t.get("status") or t.get("outcome"))] += 1
            tool = t.get("tool") or t.get("tool_name")
            if tool:
                tools[str(tool)] += 1
            err = t.get("error") or t.get("failure_reason")
            if err:
                errors[str(err)] += 1
                if len(sample_errors) < 5:
                    sample_errors.append(t)
            # Check nested steps/tool_calls if present
            for step in t.get("steps") or t.get("tool_calls") or []:
                if isinstance(step, dict):
                    s_tool = step.get("tool") or step.get("name")
                    if s_tool:
                        tools[str(s_tool)] += 1
                    if step.get("error") or step.get("status") in ("error", "failed", "timeout"):
                        anomalies.append({"trace_id": t.get("trace_id"), "step": step})
    return {
        "accounts": dict(accounts),
        "statuses": dict(statuses),
        "tools": dict(tools),
        "errors": dict(errors),
        "nested_error_count": len(anomalies),
        "nested_error_samples": anomalies[:10],
        "sample_errors": sample_errors,
    }


def inspect_configs() -> dict[str, Any]:
    out = {}
    for f in sorted((PACK_DIR / "account_config").glob("*.yaml")):
        out[f.stem] = yaml.safe_load(f.read_text(encoding="utf-8"))
    return out


def main() -> None:
    summary = {
        "events": inspect_events(),
        "requirements_csv": inspect_csv("requirements.csv"),
        "deployments_csv": inspect_csv("deployments.csv"),
        "messages": {**inspect_jsonl("messages.jsonl"), "deep": inspect_messages_deep()},
        "agent_traces": {**inspect_jsonl("agent_traces.jsonl"), "deep": inspect_traces_deep()},
        "configs": inspect_configs(),
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    print(f"Wrote forensic summary to {OUT_PATH}")
    print(json.dumps({
        "event_files": summary["events"]["file_count"],
        "event_lines": summary["events"]["total_lines"],
        "bad_json": summary["events"]["bad_json_count"],
        "schema_versions": summary["events"]["schema_versions"],
        "event_types": summary["events"]["event_types"],
        "duplicate_event_ids": summary["events"]["duplicate_event_id_count"],
        "out_of_order": summary["events"]["out_of_order_arrival_transitions"],
        "requirements": summary["requirements_csv"]["row_count"],
        "deployments": summary["deployments_csv"]["row_count"],
        "messages": summary["messages"]["row_count"],
        "agent_traces": summary["agent_traces"]["row_count"],
    }, indent=2))


if __name__ == "__main__":
    main()
