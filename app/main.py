"""FastAPI service for AntBox Deployment Desk."""

from __future__ import annotations

import logging
import os
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.db import check_db_health, get_conn
from app.ingestion import (
    EventValidationError,
    normalize_event,
    parse_raw_event_text,
    persist_event,
    record_dead_letter,
)
from app.models import DeadLetterResponse, IngestResponse

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("antbox.api")

APP_VERSION = "1.0.0"
ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"

app = FastAPI(
    title="AntBox Deployment Desk API",
    version=APP_VERSION,
    description="Idempotent webhook ingestion, contract SLA views, root-cause diagnostics, and DB-grounded daily digest.",
)

raw_origins = os.getenv("ALLOWED_ORIGINS", "*").strip()
origins = ["*"] if raw_origins == "*" else [o.strip() for o in raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False if origins == ["*"] else True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _json_safe(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_safe(v) for v in obj]
    return obj


@app.get("/health")
def health() -> dict[str, Any]:
    try:
        db_info = check_db_health()
        return {"status": "ok", "version": APP_VERSION, **db_info}
    except Exception as exc:
        logger.exception("health_check_failed")
        return JSONResponse(
            status_code=503,
            content={"status": "error", "db": str(exc), "version": APP_VERSION},
        )


@app.post(
    "/webhooks/events",
    response_model=IngestResponse,
    responses={422: {"model": DeadLetterResponse}},
)
async def ingest_webhook_event(request: Request):
    raw_bytes = await request.body()
    raw_text = raw_bytes.decode("utf-8", errors="replace").strip()
    source_file = request.headers.get("X-Source-File")

    try:
        raw_obj = parse_raw_event_text(raw_text)
        evt = normalize_event(raw_obj)
    except EventValidationError as exc:
        with get_conn() as conn:
            dl_id, is_dup = record_dead_letter(
                conn,
                raw_text=raw_text or "<EMPTY_BODY>",
                error_reason=exc.reason,
                schema_version_detected=exc.schema_version_detected,
                event_id_detected=exc.event_id_detected,
                source_file=source_file,
            )
        return JSONResponse(
            status_code=422,
            content=DeadLetterResponse(
                dead_letter_id=dl_id,
                error_reason=exc.reason,
                schema_version_detected=exc.schema_version_detected,
                event_id_detected=exc.event_id_detected,
                duplicate=is_dup,
            ).model_dump(),
        )

    with get_conn() as conn:
        is_duplicate, stage = persist_event(conn, evt)

    logger.info(
        "event_processed id=%s schema=%s type=%s account=%s dup=%s",
        evt.event_id,
        evt.schema_version,
        evt.canonical_event_type,
        evt.account,
        is_duplicate,
    )
    return IngestResponse(
        status="duplicate" if is_duplicate else "ingested",
        event_id=evt.event_id,
        schema_version=evt.schema_version,
        canonical_event_type=evt.canonical_event_type,
        duplicate=is_duplicate,
        candidate_state_stage=stage,
    )


@app.get("/api/dead-letters")
def list_dead_letters(limit: int = 50) -> dict[str, Any]:
    with get_conn(autocommit=True) as conn:
        total = conn.execute("SELECT COUNT(*) AS cnt FROM dead_letter_events").fetchone()["cnt"]
        rows = conn.execute(
            """
            SELECT id, received_at, error_reason, schema_version_detected,
                   event_id_detected, source_file, LEFT(raw_payload, 240) AS raw_preview
            FROM dead_letter_events
            ORDER BY id DESC
            LIMIT %s
            """,
            (min(max(limit, 1), 200),),
        ).fetchall()
        reasons = conn.execute(
            """
            SELECT split_part(error_reason, ':', 1) AS category, COUNT(*) AS cnt
            FROM dead_letter_events
            GROUP BY 1
            ORDER BY cnt DESC
            """
        ).fetchall()
    return _json_safe({"total": total, "by_category": reasons, "items": rows})


@app.get("/api/dashboard")
def get_dashboard(refresh: bool = False) -> dict[str, Any]:
    """Return live dashboard payload sourced directly from PostgreSQL views & diagnostics."""
    # Lazy import so digest module stays decoupled during minimal ingestion tests
    from app.digest import build_daily_digest, compute_digest_facts
    from app.diagnostics import build_diagnostics_payload

    with get_conn(autocommit=True) as conn:
        alpha = conn.execute("SELECT * FROM v_alpha_weekly_sla ORDER BY week_start").fetchall()
        beta = conn.execute("SELECT * FROM v_beta_weekly_sla ORDER BY week_start").fetchall()
        gamma = conn.execute("SELECT * FROM v_gamma_weekly_sla ORDER BY week_start").fetchall()

        raw_count = conn.execute("SELECT COUNT(*) AS c FROM raw_events").fetchone()["c"]
        dl_count = conn.execute("SELECT COUNT(*) AS c FROM dead_letter_events").fetchone()["c"]
        state_count = conn.execute("SELECT COUNT(*) AS c FROM candidate_state").fetchone()["c"]
        schema_split = conn.execute(
            "SELECT schema_version, COUNT(*) AS cnt FROM raw_events GROUP BY 1 ORDER BY 1"
        ).fetchall()

        dead_letters = conn.execute(
            """
            SELECT id, received_at, error_reason, schema_version_detected,
                   event_id_detected, source_file, LEFT(raw_payload, 220) AS raw_preview
            FROM dead_letter_events
            ORDER BY id DESC
            LIMIT 40
            """
        ).fetchall()
        dl_categories = conn.execute(
            """
            SELECT split_part(error_reason, ':', 1) AS category, COUNT(*) AS cnt
            FROM dead_letter_events
            GROUP BY 1
            ORDER BY cnt DESC
            """
        ).fetchall()

        # Hand-check candidate lists (1 representative week per account)
        alpha_hc = conn.execute(
            """
            SELECT requirement_id, role, raised_at, deadline_at, is_pending,
                   total_scheduled_candidates, valid_candidates, late_candidates,
                   out_of_hours_candidates, conflicted_candidates, is_met
            FROM v_alpha_requirement_eval
            WHERE week_start = '2026-11-02'
            ORDER BY requirement_id
            """
        ).fetchall()
        beta_hc = conn.execute(
            """
            SELECT deployment_id, candidate_id, role, start_date, day_90_date,
                   effective_end_date, end_reason, sprint_score, is_retained
            FROM v_beta_deployment_eval
            WHERE week_start = '2026-10-12'
            ORDER BY deployment_id
            """
        ).fetchall()
        gamma_hc = conn.execute(
            """
            SELECT event_id, candidate_id, requirement_id, scheduled_at, slot_start,
                   attended, is_no_show, rescheduled
            FROM v_gamma_interview_eval
            WHERE week_start = '2026-10-26'
            ORDER BY slot_start, candidate_id
            """
        ).fetchall()

        facts = compute_digest_facts(conn)
        diagnostics = build_diagnostics_payload(conn)

    use_llm = os.getenv("LLM_ENABLED", "false").lower() == "true"
    digest = build_daily_digest(facts, use_llm=use_llm, bypass_cache=refresh)

    return _json_safe({
        "health": {
            "raw_events": raw_count,
            "dead_letter_events": dl_count,
            "candidate_state_rows": state_count,
            "schema_split": schema_split,
        },
        "sla": {
            "ALPHA": alpha,
            "BETA": beta,
            "GAMMA": gamma,
        },
        "hand_checks": {
            "ALPHA": {"week_start": "2026-11-02", "rows": alpha_hc},
            "BETA": {"week_start": "2026-10-12", "rows": beta_hc},
            "GAMMA": {"week_start": "2026-10-26", "rows": gamma_hc},
        },
        "dead_letters": {
            "total": dl_count,
            "by_category": dl_categories,
            "items": dead_letters,
        },
        "digest": digest,
        "diagnostics": diagnostics,
    })


@app.post("/api/digest/refresh")
def refresh_digest(use_llm: bool = False) -> dict[str, Any]:
    from app.digest import build_daily_digest, compute_digest_facts

    with get_conn(autocommit=True) as conn:
        facts = compute_digest_facts(conn)
    return _json_safe(build_daily_digest(facts, use_llm=use_llm))


# Serve built React SPA cleanly when frontend/dist exists
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
