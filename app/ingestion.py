"""Schema v1/v2 event normalization, dead-lettering, and deterministic state engine."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import date, datetime, timezone
from typing import Any

from psycopg.types.json import Jsonb

from app.models import (
    EVENT_TYPE_MAP,
    STAGE_RANK,
    VALID_ACCOUNTS,
    NormalizedEvent,
)

logger = logging.getLogger("antbox.ingestion")


class EventValidationError(ValueError):
    """Raised when an incoming webhook event fails schema or domain validation."""

    def __init__(
        self,
        reason: str,
        schema_version_detected: str | None = None,
        event_id_detected: str | None = None,
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.schema_version_detected = schema_version_detected
        self.event_id_detected = event_id_detected


def _parse_timestamp(value: Any, field_name: str, sv: str, eid: str | None) -> datetime:
    if value is None or value == "":
        raise EventValidationError(f"invalid_timestamp: {field_name} is empty", sv, eid)
    if isinstance(value, bool):
        raise EventValidationError(f"invalid_timestamp: {field_name} is boolean", sv, eid)
    if isinstance(value, (int, float)):
        try:
            seconds = value / 1000.0 if value > 1e11 else float(value)
            return datetime.fromtimestamp(seconds, tz=timezone.utc)
        except (OSError, OverflowError, ValueError) as exc:
            raise EventValidationError(
                f"invalid_timestamp: {field_name}={value!r} ({exc})", sv, eid
            ) from exc
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError as exc:
            raise EventValidationError(
                f"invalid_timestamp: {field_name}={value!r} ({exc})", sv, eid
            ) from exc
    raise EventValidationError(f"invalid_timestamp: unsupported type for {field_name}", sv, eid)


def _parse_optional_date(value: Any, field_name: str, sv: str, eid: str | None) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip()[:10])
        except ValueError as exc:
            raise EventValidationError(
                f"invalid_date: {field_name}={value!r} ({exc})", sv, eid
            ) from exc
    raise EventValidationError(f"invalid_date: unsupported type for {field_name}", sv, eid)


def detect_schema_version(obj: dict[str, Any]) -> str:
    if obj.get("schema_version") == 2 or str(obj.get("schema_version")) == "2":
        return "v2"
    if "event_type" in obj or "occurred_at" in obj or isinstance(obj.get("data"), dict):
        return "v2"
    return "v1"


def normalize_event(raw_obj: Any) -> NormalizedEvent:
    """Validate and normalize a single schema v1 or v2 event payload."""
    if not isinstance(raw_obj, dict):
        raise EventValidationError("invalid_payload_type: expected JSON object", None, None)

    sv = detect_schema_version(raw_obj)

    if sv == "v2":
        eid = raw_obj.get("id") or raw_obj.get("event_id")
        if not eid or not isinstance(eid, str) or not eid.strip():
            raise EventValidationError("missing_event_id: v2 event requires string 'id'", sv, None)
        eid = eid.strip()

        raw_type = raw_obj.get("event_type") or raw_obj.get("type")
        if not raw_type or not isinstance(raw_type, str):
            raise EventValidationError("missing_event_type: v2 event requires 'event_type'", sv, eid)
        canonical_type = EVENT_TYPE_MAP.get(raw_type.strip())
        if not canonical_type:
            raise EventValidationError(f"unknown_event_type: {raw_type!r}", sv, eid)

        data = raw_obj.get("data")
        if not isinstance(data, dict):
            raise EventValidationError("missing_data: v2 event requires object 'data'", sv, eid)

        cand = data.get("candidate")
        cid = cand.get("id") if isinstance(cand, dict) else data.get("candidate_id")
        if not cid or not isinstance(cid, str) or not cid.strip():
            raise EventValidationError("missing_candidate_id: candidate.id is null or missing", sv, eid)
        cid = cid.strip()

        raw_acct = data.get("account_code")
        acct: str | None = None
        if raw_acct is not None and raw_acct != "":
            if not isinstance(raw_acct, str):
                raise EventValidationError(f"invalid_account: {raw_acct!r}", sv, eid)
            upper = raw_acct.strip().upper()
            if upper not in VALID_ACCOUNTS:
                raise EventValidationError(f"invalid_account: {raw_acct!r}", sv, eid)
            acct = upper

        req_id = data.get("req_id")
        req_id = str(req_id).strip() if isinstance(req_id, str) and req_id.strip() else None

        occurred_at = _parse_timestamp(raw_obj.get("occurred_at"), "occurred_at", sv, eid)
        slot_start = (
            _parse_timestamp(data.get("slot_start"), "slot_start", sv, eid)
            if data.get("slot_start") not in (None, "")
            else None
        )
        slot_tz = data.get("slot_timezone")
        rescheduled = bool(data.get("rescheduled", False))
        deployment_id = data.get("deployment_id")
        start_date = _parse_optional_date(data.get("start_date"), "start_date", sv, eid)
        end_date = _parse_optional_date(data.get("end_date"), "end_date", sv, eid)
        score = data.get("score")
        sprint_score = int(score) if isinstance(score, (int, float)) and not isinstance(score, bool) else None
    else:
        eid = raw_obj.get("event_id") or raw_obj.get("id")
        if not eid or not isinstance(eid, str) or not eid.strip():
            raise EventValidationError("missing_event_id: v1 event requires string 'event_id'", sv, None)
        eid = eid.strip()

        raw_type = raw_obj.get("type") or raw_obj.get("event_type")
        if not raw_type or not isinstance(raw_type, str):
            raise EventValidationError("missing_event_type: v1 event requires 'type'", sv, eid)
        canonical_type = EVENT_TYPE_MAP.get(raw_type.strip())
        if not canonical_type:
            raise EventValidationError(f"unknown_event_type: {raw_type!r}", sv, eid)

        cid = raw_obj.get("candidate_id")
        if not cid or not isinstance(cid, str) or not cid.strip():
            raise EventValidationError("missing_candidate_id: candidate_id is null or missing", sv, eid)
        cid = cid.strip()

        raw_acct = raw_obj.get("account")
        acct = None
        if raw_acct is not None and raw_acct != "":
            if not isinstance(raw_acct, str):
                raise EventValidationError(f"invalid_account: {raw_acct!r}", sv, eid)
            upper = raw_acct.strip().upper()
            if upper not in VALID_ACCOUNTS:
                raise EventValidationError(f"invalid_account: {raw_acct!r}", sv, eid)
            acct = upper

        req_id = raw_obj.get("requirement_id")
        req_id = str(req_id).strip() if isinstance(req_id, str) and req_id.strip() else None

        occurred_at = _parse_timestamp(raw_obj.get("ts"), "ts", sv, eid)
        payload = raw_obj.get("payload") if isinstance(raw_obj.get("payload"), dict) else {}
        slot_start = (
            _parse_timestamp(payload.get("slot_start"), "slot_start", sv, eid)
            if payload.get("slot_start") not in (None, "")
            else None
        )
        slot_tz = payload.get("slot_timezone")
        rescheduled = bool(payload.get("rescheduled", False))
        deployment_id = payload.get("deployment_id")
        start_date = _parse_optional_date(payload.get("start_date"), "start_date", sv, eid)
        end_date = _parse_optional_date(payload.get("end_date"), "end_date", sv, eid)
        score = payload.get("score")
        sprint_score = int(score) if isinstance(score, (int, float)) and not isinstance(score, bool) else None

    return NormalizedEvent(
        idempotency_key=eid,
        event_id=eid,
        schema_version=sv,
        raw_event_type=raw_type.strip(),
        canonical_event_type=canonical_type,
        candidate_id=cid,
        account=acct,
        requirement_id=req_id,
        occurred_at=occurred_at,
        slot_start=slot_start,
        slot_timezone=slot_tz if isinstance(slot_tz, str) else None,
        rescheduled=rescheduled,
        deployment_id=str(deployment_id).strip() if isinstance(deployment_id, str) and deployment_id.strip() else None,
        start_date=start_date,
        end_date=end_date,
        sprint_score=sprint_score,
        raw_payload=raw_obj,
    )


def record_dead_letter(
    conn,
    raw_text: str,
    error_reason: str,
    schema_version_detected: str | None = None,
    event_id_detected: str | None = None,
    source_file: str | None = None,
) -> tuple[int, bool]:
    """Persist a rejected payload idempotently into dead_letter_events."""
    payload_hash = hashlib.sha256(raw_text.encode("utf-8", errors="replace")).hexdigest()
    row = conn.execute(
        """
        INSERT INTO dead_letter_events (
            idempotency_hash, raw_payload, error_reason,
            schema_version_detected, event_id_detected, source_file
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (idempotency_hash) DO NOTHING
        RETURNING id
        """,
        (payload_hash, raw_text, error_reason, schema_version_detected, event_id_detected, source_file),
    ).fetchone()
    if row is not None:
        logger.warning(
            "dead_lettered id=%s event_id=%s schema=%s reason=%s",
            row["id"], event_id_detected, schema_version_detected, error_reason,
        )
        return int(row["id"]), False

    existing = conn.execute(
        "SELECT id FROM dead_letter_events WHERE idempotency_hash = %s",
        (payload_hash,),
    ).fetchone()
    return int(existing["id"]), True


def persist_event(conn, evt: NormalizedEvent) -> tuple[bool, str | None]:
    """Insert a normalized event idempotently and update candidate_state deterministically.

    Returns (is_duplicate, current_stage_or_none).
    """
    inserted = conn.execute(
        """
        INSERT INTO raw_events (
            idempotency_key, event_id, schema_version, raw_event_type, canonical_event_type,
            candidate_id, account, requirement_id, occurred_at, slot_start, slot_timezone,
            rescheduled, deployment_id, start_date, end_date, sprint_score, raw_payload
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (idempotency_key) DO NOTHING
        RETURNING event_id
        """,
        (
            evt.idempotency_key,
            evt.event_id,
            evt.schema_version,
            evt.raw_event_type,
            evt.canonical_event_type,
            evt.candidate_id,
            evt.account,
            evt.requirement_id,
            evt.occurred_at,
            evt.slot_start,
            evt.slot_timezone,
            evt.rescheduled,
            evt.deployment_id,
            evt.start_date,
            evt.end_date,
            evt.sprint_score,
            Jsonb(evt.raw_payload),
        ),
    ).fetchone()
    is_duplicate = inserted is None

    acct_scope = evt.account or "__GLOBAL__"
    req_scope = evt.requirement_id or "__NONE__"
    rank = STAGE_RANK.get(evt.canonical_event_type)

    if not is_duplicate and rank is not None:
        # Deterministic out-of-order stage update rule:
        # Highest (stage_rank, occurred_at, event_id) wins regardless of arrival order.
        conn.execute(
            """
            INSERT INTO candidate_state (
                candidate_id, account_scope, requirement_scope, account, requirement_id,
                current_stage, stage_rank, stage_occurred_at, last_event_id, last_event_at,
                sprint_score, updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
            ON CONFLICT (candidate_id, account_scope, requirement_scope) DO UPDATE SET
                current_stage = CASE
                    WHEN (EXCLUDED.stage_rank, EXCLUDED.stage_occurred_at, EXCLUDED.last_event_id)
                       > (candidate_state.stage_rank, candidate_state.stage_occurred_at, candidate_state.last_event_id)
                    THEN EXCLUDED.current_stage
                    ELSE candidate_state.current_stage
                END,
                stage_rank = CASE
                    WHEN (EXCLUDED.stage_rank, EXCLUDED.stage_occurred_at, EXCLUDED.last_event_id)
                       > (candidate_state.stage_rank, candidate_state.stage_occurred_at, candidate_state.last_event_id)
                    THEN EXCLUDED.stage_rank
                    ELSE candidate_state.stage_rank
                END,
                stage_occurred_at = CASE
                    WHEN (EXCLUDED.stage_rank, EXCLUDED.stage_occurred_at, EXCLUDED.last_event_id)
                       > (candidate_state.stage_rank, candidate_state.stage_occurred_at, candidate_state.last_event_id)
                    THEN EXCLUDED.stage_occurred_at
                    ELSE candidate_state.stage_occurred_at
                END,
                last_event_id = CASE
                    WHEN (EXCLUDED.last_event_at, EXCLUDED.last_event_id)
                       > (candidate_state.last_event_at, candidate_state.last_event_id)
                    THEN EXCLUDED.last_event_id
                    ELSE candidate_state.last_event_id
                END,
                last_event_at = GREATEST(candidate_state.last_event_at, EXCLUDED.last_event_at),
                sprint_score = COALESCE(
                    (
                        SELECT r.sprint_score FROM raw_events r
                        WHERE r.candidate_id = EXCLUDED.candidate_id
                          AND r.sprint_score IS NOT NULL
                        ORDER BY r.occurred_at DESC, r.event_id DESC
                        LIMIT 1
                    ),
                    candidate_state.sprint_score
                ),
                updated_at = NOW()
            """,
            (
                evt.candidate_id,
                acct_scope,
                req_scope,
                evt.account,
                evt.requirement_id,
                evt.canonical_event_type,
                rank,
                evt.occurred_at,
                evt.event_id,
                evt.occurred_at,
                evt.sprint_score,
            ),
        )

    state_row = conn.execute(
        """
        SELECT current_stage FROM candidate_state
        WHERE candidate_id = %s AND account_scope = %s AND requirement_scope = %s
        """,
        (evt.candidate_id, acct_scope, req_scope),
    ).fetchone()
    return is_duplicate, (state_row["current_stage"] if state_row else None)


def parse_raw_event_text(raw_text: str) -> Any:
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise EventValidationError(f"invalid_json: {exc}", None, None) from exc
