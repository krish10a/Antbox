# AntBox Forward Deployed Engineer — Deployment Desk

An end-to-end, PostgreSQL 16-backed incident-response and SLA observability desk built for the **AntBox Career Sprint ("Run the Deployment Desk")**. It ingests messy schema v1 and v2 webhook events idempotently, resolves out-of-order state deterministically, computes the exact three contract SLA views in SQL, proves root causes and YAML fixes quantitatively, ships executive partner communications, generates a strictly DB-grounded daily digest, and serves an interactive React dashboard.

- **Live Full-Stack Deployment (Vercel + Neon Postgres 16):** `https://antbox-deployment-desk.vercel.app`

---

## Root Causes Summary (1 Paragraph)

All three partner SLA breaches stemmed from a mix of silent account-config regressions and a schema v2 integration leak: on **2026-10-26**, `ops-bot` overwrote ALPHA's `timezone` from `America/Los_Angeles` to `Asia/Kolkata`, shifting 30 agent runs into IST working hours (**24/42** eligible roles affected, **59** out-of-hours slots, **65** night-time PT partner notices); on **2026-07-20**, BETA's `eligibility.min_sprint_score` was lowered from `65` to `40`, causing **7 of 8** day-90 churned interns to come from the `<65` cohort (**46.2%** retention vs **97.4%** for `≥65`); on **2026-10-19**, GAMMA's WhatsApp `reminder_template` switched to unapproved `interview_reminder_v3`, failing **111/111** reminders (`template_not_approved`) and pushing Week 8 no-shows to **33.3%** (**20.0%** across Weeks 3–8); and after the **2026-11-02** schema v2 rollout renamed `deployed` → `placement.confirmed`, the matching agent's `search_candidates` tool surfaced **33** deployed interns as `stage='bootcamp_complete'` (`available=true`), leaking **42** conflicted interviews (**22** ALPHA, **20** GAMMA) past `exclude_stages:['deployed']`. Alongside those, the pipeline absorbed **38** broken payloads, **10** mislabeled `interview.feedback_added` events, **351** duplicate event IDs, and **1,141** out-of-order arrivals.

---

## Architecture

```
events/*.jsonl (v1 + v2, dupes, out-of-order, malformed)
          │
          ▼  (HTTP POST /webhooks/events — scripts/replay.py)
┌──────────────────────────────────────────────────────────┐
│  FastAPI Service (app/main.py + app/ingestion.py)        │
│   • Canonical v1/v2 adapter (epoch ms + dot.case)        │
│   • Strict validation → dead_letter_events (HTTP 422)    │
│   • Idempotent insert (idempotency_key = event_id)       │
│   • Deterministic stage engine (rank, occurred_at, id)   │
└──────────────────────────┬───────────────────────────────┘
                           ▼
┌──────────────────────────────────────────────────────────┐
│  PostgreSQL 16 (sql/001_schema.sql + sql/002_views.sql)  │
│   • raw_events, dead_letter_events, candidate_state      │
│   • requirements, deployments_snapshot, messages, traces │
│   • v_alpha_weekly_sla, v_beta_weekly_sla,               │
│     v_gamma_weekly_sla (+ hand-check & >5pt swing SQL)   │
└──────────────┬───────────────────────────┬───────────────┘
               ▼                           ▼
┌───────────────────────────┐  ┌───────────────────────────┐
│  Grounded Digest Engine   │  │  React + Vite Dashboard   │
│  Gemini → NVIDIA NIM →    │  │  Warm editorial UI        │
│  Deterministic + strict   │  │  Framer Motion + Recharts │
│  verify_digest_grounding  │  │  Live dead-letter tester  │
└───────────────────────────┘  └───────────────────────────┘
```

---

## Clean-Machine Setup & Commands

### Option A: Docker Compose (Recommended on clean machine)
```bash
cp .env.example .env
make setup                              # Builds multi-stage image (React + FastAPI), starts Postgres 16 with healthcheck
make replay PACK_DIR=/path/to/pack      # Loads reference tables + replays ALL events via HTTP POST /webhooks/events
make views                              # Prints all 3 contract SLA views, hand-check proofs & >5pt WoW swings
make digest                             # Generates DB-grounded daily digest (--no-llm deterministic mode)
make test                               # Runs all 24 pytest tests inside Docker (falls back to local Python if Docker absent)
make down                               # Stops containers
```

### Option B: Local Python + PostgreSQL 16
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                # Point DATABASE_URL to your Postgres 16 / Neon DB
python scripts/init_db.py
uvicorn app.main:app --host 0.0.0.0 --port 8000
# In a second terminal:
python scripts/replay.py --url http://localhost:8000 --verify-idempotency
python scripts/run_views.py
python scripts/verify_config_fix.py
python scripts/digest.py --no-llm
pytest tests/ -v
```

### Build Frontend Standalone
```bash
cd frontend && npm install && npm run build
```
When `frontend/dist` exists, FastAPI serves it directly on `http://localhost:8000`. For separate Vercel hosting, set `VITE_API_BASE_URL` to your Render backend URL.

---

## Key Repository Layout

- `app/` — FastAPI backend, DB connection pool, v1/v2 ingestion, deterministic stage engine, diagnostics, grounded multi-provider LLM digest
- `sql/` — `001_schema.sql`, `002_views.sql`, `003_proofs_and_swings.sql`
- `scripts/` — `profile_pack.py`, `init_db.py`, `replay.py`, `run_views.py`, `verify_config_fix.py`, `digest.py`
- `tests/` — 24 pytest tests covering ingestion, idempotency, out-of-order replay, dead-lettering, SLA views, digest rules, grounding failures, and Gemini → NVIDIA NIM fallback
- `account_config/` — Patched `alpha.yaml`, `beta.yaml`, `gamma.yaml` + `CHANGES.md` (originals preserved in `data/pack/account_config_original/`)
- `DIAGNOSIS.md` — Full SQL-backed diagnosis across ALPHA, BETA, GAMMA + 10-min reproducible engineering bug reports
- `comms/` — `alpha_reply.md` (<250 words) and `internal_note.md` (exact 5 lines)
- `frontend/` — Vite + React + TypeScript + Tailwind + Framer Motion + Recharts dashboard
- `ASSUMPTIONS.md`, `AI_USAGE.md`, `docker-compose.yml`, `Makefile`, `render.yaml`, `frontend/vercel.json`

---

## Known Gaps & Next Steps

1. **Matching-agent patch (BUG-1):** Fixing `account_config/alpha.yaml` stops IST scheduling immediately, but blocking actively deployed v2 (`placement.confirmed`) interns requires an upstream update to `search_candidates` and a pre-schedule DB guard (modeled quantitatively in `DIAGNOSIS.md`).
2. **Producer schema enforcement (BUG-2):** Our webhook safely quarantines broken payloads and keeps mislabeled `interview.feedback_added` events from corrupting state, but upstream producers still need JSON Schema validation and fixed event-type enums.
3. **Config governance:** Add PR approvals + CI checks prohibiting unapproved Meta WhatsApp templates and automated timezone overwrites.
4. **Live LLM evaluation:** Default CLI/test mode runs `--no-llm` deterministically; Gemini and NVIDIA NIM paths are verified via unit tests and guarded by `verify_digest_grounding()`.
5. **Local Docker verification:** Docker and GNU `make` were unavailable on the development Windows host, so end-to-end verification ran against live PostgreSQL 16.15 inside WSL2 Ubuntu-24.04 plus local `.venv` Python; `Dockerfile`, `docker-compose.yml`, and `Makefile` have been audited line-by-line for clean Linux/macOS container execution.
