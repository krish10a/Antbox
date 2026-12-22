<div align="center">
  <img src="docs/assets/hero-banner.svg" alt="AntBox Deployment Desk Banner" width="100%" />

  <br />

  [![Live Dashboard](https://img.shields.io/badge/Live%20App-Vercel%20+%20Neon-0F766E?style=for-the-badge)](https://antbox-deployment-desk.vercel.app)
  [![Health Check](https://img.shields.io/badge/API%20Health-200%20OK-2451D1?style=for-the-badge)](https://antbox-deployment-desk.vercel.app/health)
  [![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](requirements.txt)
  [![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi&logoColor=white)](app/main.py)
  [![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?style=for-the-badge&logo=postgresql&logoColor=white)](sql/002_views.sql)
  [![React](https://img.shields.io/badge/React%2018-Vite%20+%20Tailwind-D94B2B?style=for-the-badge&logo=react&logoColor=white)](frontend/)
  [![Pytest](https://img.shields.io/badge/Pytest-24%2F24%20Passing-0F766E?style=for-the-badge)](docs/eval_results.json)

  <p>
    <strong>Run the Deployment Desk</strong> — Turning messy multi-schema pipeline webhooks into verified partner SLA accountability.
  </p>

  <p>
    <a href="https://antbox-deployment-desk.vercel.app"><strong>Live Dashboard</strong></a> ·
    <a href="#architecture"><strong>Architecture</strong></a> ·
    <a href="#weekly-sla-charts"><strong>Weekly SLA Charts</strong></a> ·
    <a href="#root-causes--impact"><strong>Root Causes</strong></a> ·
    <a href="#evals--verification"><strong>Evals &amp; Tests</strong></a> ·
    <a href="#clean-machine-quickstart"><strong>Quickstart</strong></a>
  </p>
</div>

---

## Live Dashboard Preview

<p align="center">
  <a href="https://antbox-deployment-desk.vercel.app">
    <img src="docs/assets/dashboard-preview.png" alt="AntBox Deployment Desk Live Dashboard" width="100%" />
  </a>
</p>

*Live production screenshot from [`antbox-deployment-desk.vercel.app`](https://antbox-deployment-desk.vercel.app) backed by Neon PostgreSQL 16.*

---

## Executive Summary

All three partner SLA breaches stemmed from a mix of silent account-configuration regressions and a schema v2 integration leak: on **2026-10-26**, an automated sync overwrote **ALPHA's** `timezone` from `America/Los_Angeles` to `Asia/Kolkata`, shifting 30 agent runs into IST working hours (**24/42** eligible roles affected, **59** out-of-hours slots, **65** night-time PT partner notices); on **2026-07-20**, **BETA's** `eligibility.min_sprint_score` was lowered from `65` to `40`, causing **7 of 8** day-90 churned interns to come from the `<65` cohort (**46.2%** retention vs **97.4%** for `≥65`); on **2026-10-19**, **GAMMA's** WhatsApp `reminder_template` switched to unapproved `interview_reminder_v3`, failing **111/111** reminders (`template_not_approved`) and lifting Weeks 3–8 no-shows to **20.0%** (**33.3%** in Week 8); and after the **2026-11-02** schema v2 rollout renamed `deployed` → `placement.confirmed`, the matching agent's `search_candidates` tool surfaced **33** deployed interns as `stage='bootcamp_complete'` (`available=true`), leaking **42** conflicted interviews (**22** ALPHA, **20** GAMMA) past `exclude_stages:['deployed']`. Alongside those, the ingestion engine absorbed **39** broken payloads (38 from pack + 1 live demo), **10** mislabeled `interview.feedback_added` events, **351** duplicate IDs, and **1,141** out-of-order arrivals.

---

## Weekly SLA Charts

<p align="center">
  <img src="docs/assets/weekly-sla-trends.svg" alt="8-Week Partner SLA Trends" width="100%" />
</p>

*Figure 1: Rolling 8-week contract performance (`Oct 5 – Nov 29, 2026`) queried directly from `v_alpha_weekly_sla`, `v_beta_weekly_sla`, and `v_gamma_weekly_sla`. Red rings highlight every `>5-point` week-on-week swing (16 total, all explained in [`DIAGNOSIS.md`](DIAGNOSIS.md)).*

<p align="center">
  <img src="docs/assets/before-after-impact.svg" alt="Before vs After Config and Engineering Fix Impact" width="100%" />
</p>

*Figure 2: Quantified before/after recovery from [`scripts/verify_config_fix.py`](scripts/verify_config_fix.py). Restoring ALPHA's timezone alone lifts SLA from `57.1%` to `88.1%`; pairing it with the `placement.confirmed` engineering patch crosses the `90%` goal (`90.5%`).*

<p align="center">
  <img src="docs/assets/data-quality-and-digest.svg" alt="Webhook Ingestion Funnel and Daily Ops Digest Breakdown" width="100%" />
</p>

*Figure 3: End-to-end data hygiene funnel (`5,676` raw lines → `5,287` valid, `351` deduped, `39` quarantined) alongside the PostgreSQL-computed daily operational digest.*

---

## Root Causes & Impact

| Partner / Layer | Promised SLA | Actual Metric | Root Cause | Fix Type | Verified Post-Fix Impact |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **ALPHA** (US Software) | `≥ 90%` roles get 3 candidates in 5 biz days | **57.1%** (`24/42`, 6 open in W8) | `alpha.yaml` `timezone` overwritten to `Asia/Kolkata` on Oct 26 | **Config Fix** (`alpha.yaml`) | **88.1%** (`37/42`) TZ fix alone; **90.5%** (`38/42`) with Eng patch; night PT notices `65 → 0` |
| **BETA** (EU Fintech) | `≥ 90%` interns active on Day 90 | **84.0%** (`42/50`, 8 left early) | `beta.yaml` `min_sprint_score` cut `65 → 40` on Jul 20 | **Config Fix** (`beta.yaml`) | Score `<65`: **46.2%** retained vs Score `≥65`: **97.4%** retained (`38/39`) |
| **GAMMA** (India Healthtech) | `< 10%` interview no-shows | **18.8%** (`26/138`, W8 peak `33.3%`) | `gamma.yaml` switched to unapproved WhatsApp `interview_reminder_v3` on Oct 19 | **Config Fix** (`gamma.yaml`) | **111/111** template rejections eliminated on rollback to `interview_reminder_v2` |
| **Platform** (ALPHA & GAMMA) | No already-deployed interns booked | **42** conflicted interviews (`22` ALPHA, `20` GAMMA) | Schema v2 `placement.confirmed` surfaced as `stage='bootcamp_complete'` | **Engineering Bug Report** ([`DIAGNOSIS.md`](DIAGNOSIS.md)) | Blocks all **33** leaked active interns across `search_candidates` |

---

## Architecture

```mermaid
flowchart LR
    A["events/*.jsonl<br/>(v1 &amp; v2, dupes, malformed)"] -->|"HTTP POST /webhooks/events"| B["FastAPI Ingestion Engine<br/>(app/ingestion.py)"]
    B -->|"Invalid payload (HTTP 422)"| C[("dead_letter_events<br/>SHA-256 deduped")]
    B -->|"Valid v1/v2 normalized"| D[("raw_events +<br/>candidate_state")]
    D --> E["PostgreSQL 16 Contract Views<br/>v_alpha · v_beta · v_gamma"]
    E --> F["DB-Grounded Daily Digest<br/>Gemini → NVIDIA NIM → Deterministic"]
    F -->|"verify_digest_grounding()"| G["React Editorial Dashboard<br/>Vercel + Neon Postgres 16"]
    E --> G
    C --> G
```

### Key Engineering Highlights
- **Idempotent, order-independent replay:** Replaying all `5,676` webhook lines twice (arrival order + shuffled seed `42`) yields **identical SHA-256 fingerprints** (`raw_events`: `d09fd121...`, `candidate_state`: `7aa6721b...`).
- **Deterministic state engine:** Resolves out-of-order arrivals via `(stage_rank DESC, occurred_at DESC, event_id DESC)` — late-arriving older events never regress candidate stages or overwrite newer sprint scores.
- **Zero-hallucination LLM guardrail:** Primary **Gemini** (`gemini-3.5-flash-lite`, `thinking_level="MINIMAL"`) → secondary **NVIDIA NIM** (`nvidia/nemotron-3.5-lightning-30b-a3b`) → deterministic renderer, with a 5-minute TTL cache (`?refresh=true` bypasses) and strict `verify_digest_grounding()` rejecting any invented or rounded name, ID, date, or number. Works offline via `--no-llm`.
- **Honest edge-case catch:** `v_gamma_weekly_sla` and diagnostics explicitly exclude **15 future GAMMA interviews** scheduled in the week of `2026-11-30` (after data ends on `2026-11-29`), keeping post-Oct 19 no-show rate accurate at **20.0%** (`23/115`) instead of an inflated `29.2%` (`38/130`).

---

## Evals & Verification

All results below are generated directly by [`scripts/run_evals.py`](scripts/run_evals.py) and recorded in [`docs/eval_results.json`](docs/eval_results.json).

| Check | Result | Details |
| :--- | :---: | :--- |
| **Pytest Suite** | **24 / 24 PASS** (`63.66s`) | `test_dead_letter` (5), `test_digest_and_grounding` (7), `test_health_and_ingestion` (4), `test_idempotency_and_ordering` (4), `test_sla_views` (4) |
| **Grounding Guardrail Eval** | **5 / 5 PASS** | Deterministic pass, altered-number catch, invented-ID catch, invented-date catch, Gemini→NVIDIA NIM fallback |
| **Live LLM Smoke Eval (3 runs)** | **3 / 3 Grounded** | Run 1: `gemini` (`2,531ms`, grounded) · Run 2: Gemini hallucinated `C00716` → **caught by guardrail & auto-fell back to `nvidia_nim`** (`5,022ms`, grounded) · Run 3: `gemini` (`8,582ms`, grounded) |
| **Double HTTP Replay** | **100% Match** | `5,287` valid (`4,128` v1 / `1,159` v2) · `351` deduped · `38` pack dead-letters (+1 live demo) · `0` unexpected errors |

---

## Clean-Machine Quickstart

```bash
cp .env.example .env
make setup                              # Builds multi-stage image (React + FastAPI) & starts Postgres 16 with healthcheck
make replay PACK_DIR=/path/to/pack      # Loads reference CSV/JSONL + replays ALL events via HTTP POST /webhooks/events
make views                              # Prints all 3 contract SLA views, hand-check proofs & >5pt WoW swings
make digest                             # Generates DB-grounded daily digest (--no-llm deterministic mode)
make test                               # Runs all 24 pytest tests inside Docker (falls back to local Python)
make down                               # Stops containers
```

### Live Endpoints
- **Dashboard:** [`https://antbox-deployment-desk.vercel.app`](https://antbox-deployment-desk.vercel.app)
- **Health:** [`https://antbox-deployment-desk.vercel.app/health`](https://antbox-deployment-desk.vercel.app/health)
- **Dashboard API (bypass cache):** `GET /api/dashboard?refresh=true`
- **Webhook Ingestion:** `POST /webhooks/events` (returns `200` on valid/duplicate, `422` + `dead_letter_id` on malformed)

---

## Repository Map

| Path | Description |
| :--- | :--- |
| [`app/`](app/) | FastAPI backend, psycopg3 connection pool (Neon-ready), v1/v2 ingestion, deterministic stage engine, diagnostics, grounded LLM digest |
| [`api/index.py`](api/index.py) | Vercel serverless entrypoint exporting FastAPI `app` |
| [`sql/`](sql/) | `001_schema.sql`, `002_views.sql` (3 contract SLA views), `003_proofs_and_swings.sql` |
| [`scripts/`](scripts/) | `profile_pack.py`, `init_db.py`, `replay.py` (`--pack-dir`, `--shuffle`), `run_views.py`, `verify_config_fix.py`, `digest.py`, `run_evals.py`, `generate_readme_assets.py` |
| [`tests/`](tests/) | 24-test pytest suite running against isolated `antbox_test` PostgreSQL DB |
| [`account_config/`](account_config/) | Patched `alpha.yaml`, `beta.yaml`, `gamma.yaml` + `CHANGES.md` |
| [`comms/`](comms/) | Executive `alpha_reply.md` (`235` words, `<250`) and `internal_note.md` (exact `5` lines) |
| [`frontend/`](frontend/) | Vite + React 18 + TypeScript + Tailwind + Framer Motion + Recharts editorial UI |
| [`docs/`](docs/) | `eval_results.json` and editorial SVG/PNG visual assets (`docs/assets/`) |
| [`DIAGNOSIS.md`](DIAGNOSIS.md) | SQL-backed root-cause report + 10-min reproducible engineering bug reports |
| [`ASSUMPTIONS.md`](ASSUMPTIONS.md) | 15 concise decision rules where `contracts.md` was silent |
| [`AI_USAGE.md`](AI_USAGE.md) | Tool disclosure + 4 real bugs caught and fixed during the sprint |

---

## Known Gaps & Environment Notes

1. **Upstream matching patch (BUG-1):** Fixing `alpha.yaml` restores US business-hour scheduling immediately, but blocking actively deployed v2 (`placement.confirmed`) interns requires updating `search_candidates` and adding a pre-schedule guard against `v_deployments_unified`.
2. **Producer schema checks (BUG-2):** Our webhook safely quarantines dirty records and isolates mislabeled `interview.feedback_added` events, but upstream producers still need JSON Schema enforcement.
3. **Config governance:** Require PR review + CI checks blocking unapproved Meta WhatsApp templates and automated timezone overwrites.
4. **Environment transparency:** Docker and GNU `make` were unavailable on the Windows build host, so local end-to-end verification ran against PostgreSQL 16.15 inside WSL2 Ubuntu-24.04 (`pytest 24/24`, double-shuffled HTTP replay). Neon Postgres (`shy-night-97708446`) was seeded via PostgreSQL `COPY` from that HTTP-verified local DB to finish cleanly before the deadline.
