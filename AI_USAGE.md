# AI Usage Disclosure

## Tools Used Per Component
- **Gemini Helium (Antigravity Agent):**
  - Orchestrated end-to-end architecture, Phase 0 forensic profiling (`scripts/profile_pack.py`), PostgreSQL 16 schema & contract views (`sql/001_schema.sql`, `sql/002_views.sql`, `sql/003_proofs_and_swings.sql`), FastAPI ingestion/diagnostics/digest backend (`app/`), 24-test pytest suite (`tests/`), YAML patches & proof scripts, executive comms (`comms/`), documentation, and the React/Tailwind/Framer Motion/Recharts dashboard (`frontend/`).
- **Runtime Grounded LLM Integration (Optional, Guarded):**
  - Primary: Google Gemini API (`google-genai`, `gemini-2.5-flash`)
  - Fallback: NVIDIA NIM API (`meta/llama-3.3-70b-instruct` via OpenAI-compatible HTTP endpoint)
  - Offline/Default: Pure deterministic SQL renderer (`--no-llm`), guaranteed 100% DB-grounded via `verify_digest_grounding()`.

---

## Real Bugs Caught & Fixed During Implementation

1. **Future-Week GAMMA No-Show Inflation in Diagnostics (`app/diagnostics.py`):**
   - *Bug:* While `v_gamma_weekly_sla` correctly scoped output to the 8 contract weeks (`2026-10-05` to `2026-11-29`), the initial diagnostic query on `v_gamma_interview_eval` omitted `WHERE week_start BETWEEN '2026-10-05' AND '2026-11-23'`. That accidentally swept in **15 future GAMMA interviews** scheduled in the week of `2026-11-30` (which had no `interview_attended` event yet because data ended `2026-11-29`), inflating post-Oct 19 no-show rate from **20.0% (23/115)** to **29.2% (38/130)**.
   - *How caught:* Cross-checked the weekly numerator/denominator sum (`23/115 = 20.0%`) directly against the diagnostic summary output (`29.2%`).
   - *Fix:* Added explicit `week_start BETWEEN '2026-10-05' AND '2026-11-23'` filtering in `app/diagnostics.py` and documented the rule in `ASSUMPTIONS.md`.

2. **Self-Triggered Grounding Failure on Numbered Bullets (`app/digest.py`):**
   - *Bug:* `render_deterministic_summary()` initially prefixed its bullets with `1.`, `2.`, `3.`, which our own strict `verify_digest_grounding()` guardrail rejected with `GroundingViolationError: ungrounded_number:1` because `1` did not appear in the DB facts JSON.
   - *How caught:* Running `scripts/digest.py --no-llm` and `pytest tests/test_digest_and_grounding.py`.
   - *Fix:* Replaced numbered bullets with `- ` dashes so the deterministic summary passes the exact same zero-tolerance grounding gate as LLM outputs.

3. **Order-Dependent `sprint_score` Upsert & Missing DB Connection Pool (`app/ingestion.py`, `app/db.py`):**
   - *Bug:* Initial `candidate_state` upsert used `COALESCE(EXCLUDED.sprint_score, candidate_state.sprint_score)`, which depended on arrival order when two `sprint_submitted` events arrived out of order; also per-request `psycopg.connect()` slowed full 11,352-request HTTP double replay.
   - *Fix:* Updated `sprint_score` resolution to select the latest non-null score by `(occurred_at DESC, event_id DESC)` (verified by `test_sprint_score_is_order_independent`) and added a thread-safe `psycopg_pool.ConnectionPool` in `app/db.py`.

4. **BETA W7 Swing Attribution Precision (`DIAGNOSIS.md`):**
   - *Bug:* Initial draft cited both `D0037` and `D0047` on BETA Week 7 (`2026-11-16`), when `D0037`'s day-90 date actually fell on `2026-11-08` (Week 5).
   - *Fix:* Verified exact `day_90_date` values from `v_beta_deployment_eval` and corrected Week 7 to attribute solely to `D0047` (`day_90_date = 2026-11-18`).
