"""Deterministic daily digest queries + grounded multi-provider LLM summarizer.

HARD RULE: The LLM NEVER writes to PostgreSQL and NEVER computes or decides
any number. Every identifier, candidate ID, date, and number in the generated
summary MUST exist verbatim in the DB-computed `facts` payload.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import httpx

logger = logging.getLogger("antbox.digest")

DIGEST_CACHE_TTL_S = 300.0
_CACHE_LOCK = threading.Lock()
_DIGEST_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_NVIDIA_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
GEMINI_TIMEOUT_MS = 10000  # Gemini API rejects deadlines shorter than 10s
NVIDIA_TIMEOUT_SECONDS = 8.0

ACTIVE_PIPELINE_STAGES = (
    "shortlisted",
    "interview_scheduled",
    "interview_attended",
    "offer_sent",
)


class GroundingViolationError(ValueError):
    """Raised when an LLM summary introduces any ungrounded ID, name, date, or number."""

    def __init__(self, violations: list[str]) -> None:
        self.violations = violations
        super().__init__(f"Digest grounding failed: {', '.join(violations)}")


def working_hours_between(start_utc: datetime, end_utc: datetime) -> float:
    """Count elapsed weekday (Mon-Fri) hours between two UTC datetimes (excludes Sat/Sun).

    Working-hour rule: 24 working hours per weekday (Monday 00:00 UTC to Friday 23:59:59 UTC),
    excluding Saturday and Sunday entirely. 48 working hours = 2 full business days.
    """
    if start_utc.tzinfo is None:
        start_utc = start_utc.replace(tzinfo=timezone.utc)
    if end_utc.tzinfo is None:
        end_utc = end_utc.replace(tzinfo=timezone.utc)
    start_utc = start_utc.astimezone(timezone.utc)
    end_utc = end_utc.astimezone(timezone.utc)
    if end_utc <= start_utc:
        return 0.0

    total_seconds = 0.0
    cur = start_utc
    while cur < end_utc:
        next_day = datetime(cur.year, cur.month, cur.day, tzinfo=timezone.utc) + timedelta(days=1)
        seg_end = min(next_day, end_utc)
        if cur.weekday() < 5:  # Mon=0 .. Fri=4
            total_seconds += (seg_end - cur).total_seconds()
        cur = seg_end
    return round(total_seconds / 3600.0, 1)


def is_outside_local_working_hours(sent_at: datetime, tz_name: str) -> tuple[bool, str, int]:
    """Return (is_off_hours, local_iso_str, local_hour). Working hours: Mon-Fri 09:00-18:00 local."""
    if sent_at.tzinfo is None:
        sent_at = sent_at.replace(tzinfo=timezone.utc)
    local_dt = sent_at.astimezone(ZoneInfo(tz_name))
    is_weekend = local_dt.weekday() >= 5
    outside_clock = local_dt.hour < 9 or local_dt.hour >= 18
    return (is_weekend or outside_clock), local_dt.isoformat(), local_dt.hour


def compute_digest_facts(conn, as_of: datetime | None = None) -> dict[str, Any]:
    """Compute all 3 required daily digest sections strictly from PostgreSQL."""
    if as_of is None:
        row = conn.execute("SELECT MAX(occurred_at) AS max_ts FROM raw_events").fetchone()
        as_of = row["max_ts"] or datetime.now(timezone.utc)
    if as_of.tzinfo is None:
        as_of = as_of.replace(tzinfo=timezone.utc)

    # 1. Candidates stuck at one active account-scoped stage > 48 working hours
    state_rows = conn.execute(
        """
        SELECT candidate_id, account, requirement_id, current_stage, stage_occurred_at
        FROM candidate_state
        WHERE account IS NOT NULL
          AND current_stage = ANY(%s)
        ORDER BY stage_occurred_at ASC, candidate_id ASC
        """,
        (list(ACTIVE_PIPELINE_STAGES),),
    ).fetchall()

    stuck_all: list[dict[str, Any]] = []
    for r in state_rows:
        wh = working_hours_between(r["stage_occurred_at"], as_of)
        if wh > 48.0:
            stuck_all.append({
                "candidate_id": r["candidate_id"],
                "account": r["account"],
                "requirement_id": r["requirement_id"],
                "stage": r["current_stage"],
                "since_date": r["stage_occurred_at"].astimezone(timezone.utc).strftime("%Y-%m-%d"),
                "working_hours_stuck": wh,
            })

    # 2. Candidates active on 2+ accounts simultaneously (excluding offboarded deployments)
    active_rows = conn.execute(
        """
        WITH active_pipeline AS (
            SELECT DISTINCT candidate_id, account, current_stage AS status, requirement_id AS ref_id
            FROM candidate_state
            WHERE account IS NOT NULL
              AND current_stage IN ('shortlisted', 'interview_scheduled', 'interview_attended', 'offer_sent')
        ),
        active_deployed AS (
            SELECT DISTINCT candidate_id, account, 'deployed' AS status, deployment_id AS ref_id
            FROM v_deployments_unified
            WHERE effective_end_date IS NULL OR effective_end_date > %s::date
        ),
        combined AS (
            SELECT * FROM active_pipeline
            UNION ALL
            SELECT * FROM active_deployed
        )
        SELECT
            candidate_id,
            array_agg(DISTINCT account ORDER BY account) AS accounts,
            COUNT(DISTINCT account) AS account_count,
            bool_or(status = 'deployed') AS has_active_deployment,
            array_agg(DISTINCT (account || ':' || status) ORDER BY (account || ':' || status)) AS details
        FROM combined
        GROUP BY candidate_id
        HAVING COUNT(DISTINCT account) >= 2
        ORDER BY bool_or(status = 'deployed') DESC, COUNT(DISTINCT account) DESC, candidate_id ASC
        """,
        (as_of.date(),),
    ).fetchall()

    dual_account: list[dict[str, Any]] = [
        {
            "candidate_id": r["candidate_id"],
            "accounts": r["accounts"],
            "account_count": int(r["account_count"]),
            "has_active_deployment": bool(r["has_active_deployment"]),
            "details": r["details"],
        }
        for r in active_rows
    ]

    # 3. Messages sent outside recipient's local working hours (Mon-Fri 09:00-18:00 local)
    msg_rows = conn.execute(
        """
        SELECT message_id, account, recipient_type, recipient_id, template,
               sent_at, recipient_timezone, delivery_status, error
        FROM messages
        ORDER BY sent_at DESC, message_id ASC
        """
    ).fetchall()

    off_hours_msgs: list[dict[str, Any]] = []
    off_hours_by_acct_type: dict[str, int] = {}
    for m in msg_rows:
        outside, local_iso, local_hr = is_outside_local_working_hours(
            m["sent_at"], m["recipient_timezone"]
        )
        if outside:
            key = f"{m['account']}:{m['recipient_type']}"
            off_hours_by_acct_type[key] = off_hours_by_acct_type.get(key, 0) + 1
            off_hours_msgs.append({
                "message_id": m["message_id"],
                "account": m["account"],
                "recipient_type": m["recipient_type"],
                "recipient_id": m["recipient_id"],
                "template": m["template"],
                "sent_local": local_iso,
                "local_date": local_iso[:10],
                "local_hour": local_hr,
                "recipient_timezone": m["recipient_timezone"],
                "delivery_status": m["delivery_status"],
            })

    failed_msgs_count = sum(1 for m in msg_rows if m["delivery_status"] != "delivered")

    # Sort partner off-hours notices first for visibility
    off_hours_msgs_sorted = sorted(
        off_hours_msgs,
        key=lambda x: (0 if x["recipient_type"] == "partner_interviewer" else 1, x["sent_local"]),
        reverse=False,
    )

    stuck_by_acct: dict[str, int] = {}
    for s in stuck_all:
        stuck_by_acct[s["account"]] = stuck_by_acct.get(s["account"], 0) + 1

    # Prioritize most-stuck distinct candidates in preview list
    stuck_top = sorted(stuck_all, key=lambda x: (-x["working_hours_stuck"], x["candidate_id"]))[:20]

    return {
        "as_of_date": as_of.astimezone(timezone.utc).strftime("%Y-%m-%d"),
        "working_hours_rule": "Mon-Fri 24h/day (weekends excluded); >48 working hours = >2 business days",
        "message_hours_rule": "Mon-Fri 09:00-18:00 in recipient_timezone",
        "counts": {
            "stuck_over_48h_total": len(stuck_all),
            "stuck_by_account": stuck_by_acct,
            "dual_account_total": len(dual_account),
            "dual_account_with_active_deployment": sum(1 for d in dual_account if d["has_active_deployment"]),
            "off_hours_messages_total": len(off_hours_msgs),
            "off_hours_partner_notices": sum(1 for m in off_hours_msgs if m["recipient_type"] == "partner_interviewer"),
            "off_hours_by_account_type": off_hours_by_acct_type,
            "failed_messages_total": failed_msgs_count,
        },
        "stuck_over_48h_sample": stuck_top,
        "dual_account_candidates": dual_account[:30],
        "off_hours_messages_sample": off_hours_msgs_sorted[:20],
        # Compact flat allowlists used strictly by verify_digest_grounding
        "_all_valid_candidate_ids": sorted(
            {s["candidate_id"] for s in stuck_all}
            | {d["candidate_id"] for d in dual_account}
            | {m["recipient_id"] for m in off_hours_msgs if m["recipient_id"].startswith("C")}
        ),
        "_all_valid_req_ids": sorted(
            {s["requirement_id"] for s in stuck_all if s.get("requirement_id")}
        ),
        "_all_valid_msg_ids": sorted({m["message_id"] for m in off_hours_msgs}),
    }


def _collect_grounding_allowlists(db_facts: dict[str, Any]) -> tuple[set[str], set[str], set[str]]:
    """Extract allowed numbers, dates, and entity IDs verbatim from db_facts."""
    public_facts = {k: v for k, v in db_facts.items() if not k.startswith("_")}
    blob = json.dumps(public_facts, default=str)

    allowed_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", blob))
    # Remove leading zeros confusion and include integer representation only if already exact
    allowed_dates = set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", blob))
    allowed_ids = set(
        re.findall(
            r"\b(?:C\d{4,6}|R-[A-Z]+-\d{3}|D\d{4}|msg_[a-f0-9]+|run_[a-f0-9]+|evt_[a-f0-9]+)\b",
            blob,
        )
    )
    allowed_ids.update(db_facts.get("_all_valid_candidate_ids", []))
    allowed_ids.update(db_facts.get("_all_valid_req_ids", []))
    allowed_ids.update(db_facts.get("_all_valid_msg_ids", []))
    # Always allow the threshold constant "48" and "2" and "09"/"18" from the rule text
    allowed_numbers.update({"48", "2", "09", "18"})
    return allowed_numbers, allowed_dates, allowed_ids


def _extract_suspicious_names(text: str, allowed_blob: str) -> list[str]:
    """Detect capitalized person-like names (e.g. 'John Doe') not present in db_facts."""
    # Common non-name English prose phrases to ignore
    ignored = {
        "Daily Ops", "Ops Digest", "AntBox", "Active Deployment", "Working Hours",
        "Local Hours", "Off Hours", "Dual Account", "Pipeline Stage", "Partner Notices",
        "ALPHA", "BETA", "GAMMA", "UTC", "IST", "PST", "PDT", "CET", "CEST",
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    }
    violations: list[str] = []
    # Match two consecutive capitalized alphabetic words like "Priya Sharma" or "John Doe"
    for match in re.finditer(r"\b([A-Z][a-z]{2,}\s+[A-Z][a-z]{2,})\b", text):
        phrase = match.group(1)
        if phrase in ignored:
            continue
        if phrase.lower() not in allowed_blob.lower():
            violations.append(f"ungrounded_name:{phrase}")
    return violations


def verify_digest_grounding(summary_text: str, db_facts: dict[str, Any]) -> None:
    """Verify every ID, date, number, and person-like name in summary_text exists verbatim in db_facts.

    Raises GroundingViolationError on any mismatch.
    """
    allowed_numbers, allowed_dates, allowed_ids = _collect_grounding_allowlists(db_facts)
    public_blob = json.dumps({k: v for k, v in db_facts.items() if not k.startswith("_")}, default=str)
    violations: list[str] = []

    # 1. Verify all entity IDs
    for eid in re.findall(
        r"\b(?:C\d{4,6}|R-[A-Z]+-\d{3}|D\d{4}|msg_[a-f0-9]+|run_[a-f0-9]+|evt_[a-f0-9]+)\b",
        summary_text,
    ):
        if eid not in allowed_ids:
            violations.append(f"ungrounded_id:{eid}")

    # 2. Verify all ISO dates
    for d in re.findall(r"\b\d{4}-\d{2}-\d{2}\b", summary_text):
        if d not in allowed_dates:
            violations.append(f"ungrounded_date:{d}")

    # Strip IDs and ISO dates before checking standalone numbers so "C00548" or "2026-11-29" don't double-match
    scrubbed = re.sub(
        r"\b(?:C\d{4,6}|R-[A-Z]+-\d{3}|D\d{4}|msg_[a-f0-9]+|run_[a-f0-9]+|evt_[a-f0-9]+|\d{4}-\d{2}-\d{2})\b",
        " ",
        summary_text,
    )
    # 3. Verify all standalone numbers (also reject comma-formatted altered numbers)
    for num in re.findall(r"\b\d+(?:,\d{3})*(?:\.\d+)?\b", scrubbed):
        normalized = num.replace(",", "")
        if normalized not in allowed_numbers:
            violations.append(f"ungrounded_number:{num}")

    # 4. Verify no hallucinated person names
    violations.extend(_extract_suspicious_names(summary_text, public_blob))

    if violations:
        raise GroundingViolationError(sorted(set(violations)))


def render_deterministic_summary(db_facts: dict[str, Any]) -> str:
    """Render a strictly DB-grounded plain-English ops digest without calling any LLM."""
    c = db_facts["counts"]
    lines = [
        f"AntBox Daily Ops Digest (as of {db_facts['as_of_date']}):",
        (
            f"- Stuck >48 working hours: {c['stuck_over_48h_total']} account-stage records "
            f"(ALPHA: {c['stuck_by_account'].get('ALPHA', 0)}, "
            f"BETA: {c['stuck_by_account'].get('BETA', 0)}, "
            f"GAMMA: {c['stuck_by_account'].get('GAMMA', 0)})."
        ),
        (
            f"- Active on 2+ accounts simultaneously: {c['dual_account_total']} candidates "
            f"({c['dual_account_with_active_deployment']} currently deployed at another partner)."
        ),
        (
            f"- Off-hours messages (outside Mon-Fri 09:00-18:00 local): {c['off_hours_messages_total']} messages "
            f"({c['off_hours_partner_notices']} partner notices; {c['failed_messages_total']} total failed deliveries)."
        ),
    ]
    if db_facts["dual_account_candidates"]:
        sample_dual = ", ".join(d["candidate_id"] for d in db_facts["dual_account_candidates"][:5])
        lines.append(f"Top dual-account IDs: {sample_dual}.")
    if db_facts["stuck_over_48h_sample"]:
        top_s = db_facts["stuck_over_48h_sample"][0]
        lines.append(
            f"Longest stuck record: {top_s['candidate_id']} on {top_s['account']} "
            f"({top_s['working_hours_stuck']} working hours since {top_s['since_date']})."
        )
    return "\n".join(lines)


def _call_gemini(prompt: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not configured")
    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    from google import genai  # type: ignore
    from google.genai import types  # type: ignore

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=GEMINI_TIMEOUT_MS),
    )
    config_kwargs: dict[str, Any] = {
        "temperature": 0.0,
        "max_output_tokens": 450,
    }
    if hasattr(types, "ThinkingConfig"):
        try:
            config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="MINIMAL")
        except Exception:
            pass
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(**config_kwargs),
    )
    text = getattr(response, "text", None)
    if not text or not text.strip():
        raise RuntimeError("Gemini returned empty response")
    return text.strip()


def _call_nvidia_nim(prompt: str) -> str:
    api_key = os.getenv("NVIDIA_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("NVIDIA_API_KEY not configured")
    base_url = (os.getenv("NVIDIA_BASE_URL", DEFAULT_NVIDIA_BASE_URL).strip() or DEFAULT_NVIDIA_BASE_URL).rstrip("/")
    model = os.getenv("NVIDIA_MODEL", DEFAULT_NVIDIA_MODEL).strip() or DEFAULT_NVIDIA_MODEL
    resp = httpx.post(
        f"{base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are an executive operations assistant. Write 3-4 crisp dash-prefixed bullet points "
                        "using plain English. DO NOT number bullets (never write 1., 2., 3.). "
                        "Copy EVERY candidate ID, date (YYYY-MM-DD), and number verbatim from the JSON. "
                        "Never round, add, subtract, infer, or invent any name, date, ID, or number."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.0,
            "max_tokens": 600,
            "chat_template_kwargs": {"enable_thinking": False},
        },
        timeout=NVIDIA_TIMEOUT_SECONDS,
    )
    resp.raise_for_status()
    data = resp.json()
    content = data["choices"][0]["message"].get("content")
    if not content or not content.strip():
        raise RuntimeError("NVIDIA NIM returned empty content")
    return content.strip()


def build_daily_digest(
    db_facts: dict[str, Any],
    use_llm: bool = True,
    bypass_cache: bool = False,
) -> dict[str, Any]:
    """Build daily digest with 5-min TTL cache, Gemini -> NVIDIA NIM -> Deterministic fallback + grounding gate."""
    public_facts = {k: v for k, v in db_facts.items() if not k.startswith("_")}
    cache_key = json.dumps(
        {
            "use_llm": use_llm,
            "as_of_date": public_facts["as_of_date"],
            "counts": public_facts["counts"],
        },
        sort_keys=True,
    )
    if use_llm and not bypass_cache:
        with _CACHE_LOCK:
            cached = _DIGEST_CACHE.get(cache_key)
            if cached and (time.monotonic() - cached[0]) < DIGEST_CACHE_TTL_S:
                return dict(cached[1])

    prompt = (
        "Summarize these exact PostgreSQL daily ops facts in 3-4 crisp plain-English bullet points starting with '- '. "
        "CRITICAL RULES:\n"
        "- Never use numbered bullets (no 1., 2., 3.).\n"
        "- Copy EVERY number, ISO date (YYYY-MM-DD), and candidate ID verbatim.\n"
        "- Never round, sum, subtract, or introduce any external name, date, or number.\n"
        "- Keep it concise for a non-technical executive.\n\n"
        f"{json.dumps({'as_of_date': public_facts['as_of_date'], 'counts': public_facts['counts'], 'top_dual': public_facts['dual_account_candidates'][:5], 'top_stuck': public_facts['stuck_over_48h_sample'][:3]}, indent=2)}"
    )

    provider = "deterministic"
    summary = ""
    fallback_notes: list[str] = []

    if use_llm:
        for name, caller in (("gemini", _call_gemini), ("nvidia_nim", _call_nvidia_nim)):
            try:
                candidate_text = caller(prompt)
                verify_digest_grounding(candidate_text, db_facts)
                provider = name
                summary = candidate_text
                break
            except GroundingViolationError as gve:
                logger.warning("llm_grounding_failed provider=%s violations=%s", name, gve.violations)
                fallback_notes.append(f"{name}: grounding violation ({', '.join(gve.violations[:3])})")
            except Exception as exc:
                logger.info("llm_provider_unavailable provider=%s error=%s", name, exc)
                fallback_notes.append(f"{name}: unavailable ({exc})")

    if not summary:
        summary = render_deterministic_summary(db_facts)
        verify_digest_grounding(summary, db_facts)
        provider = "deterministic"

    result = {
        "as_of_date": public_facts["as_of_date"],
        "provider": provider,
        "db_grounded": True,
        "grounded": True,
        "summary": summary,
        "fallback_notes": fallback_notes,
        "working_hours_rule": public_facts["working_hours_rule"],
        "message_hours_rule": public_facts["message_hours_rule"],
        "counts": public_facts["counts"],
        "stuck_over_48h_sample": public_facts["stuck_over_48h_sample"],
        "dual_account_candidates": public_facts["dual_account_candidates"],
        "off_hours_messages_sample": public_facts["off_hours_messages_sample"],
    }
    if use_llm:
        with _CACHE_LOCK:
            _DIGEST_CACHE[cache_key] = (time.monotonic(), dict(result))
    return result
