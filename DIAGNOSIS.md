# AntBox Deployment Desk — Root-Cause Diagnosis

All counts, IDs, and queries below come directly from the replayed PostgreSQL 16 database (`raw_events`: 5,287 valid events, `dead_letter_events`: 38 quarantined, 351 exact duplicates deduplicated, `requirements`: 104, `deployments_snapshot`: 122, `messages`: 1,248, `agent_traces`: 104).

---

## Executive Summary Table

| ID | Account | Category | Root Cause | Impact | Fix |
|----|---------|----------|------------|--------|-----|
| RC-1 | ALPHA | **Config Fix** | `alpha.yaml` `timezone` changed `America/Los_Angeles` → `Asia/Kolkata` by `ops-bot` on `2026-10-26` | 30 agent runs used IST; **24/42** eligible reqs had **59** out-of-hours slots; **65** night-time PT partner notices (**123** incl. weekends) | Restored `timezone: America/Los_Angeles` |
| RC-2 | BETA | **Config Fix** | `beta.yaml` `eligibility.min_sprint_score` cut `65` → `40` by `rahul.ops` on `2026-07-20` | **7 of 8** day-90 churned interns scored `< 65` (46.2% retention vs 97.4% for `≥ 65`) | Restored `min_sprint_score: 65` |
| RC-3 | GAMMA | **Config Fix** | `gamma.yaml` `messages.reminder_template` changed to unapproved `interview_reminder_v3` by `neha.ops` on `2026-10-19` | **111/111** WhatsApp reminders failed (`template_not_approved`); no-shows climbed to **20.0%** across Weeks 3–8 (33.3% in Week 8) | Rolled back to `interview_reminder_v2` |
| RC-4 | PLATFORM (ALPHA & GAMMA) | **Engineering Bug** | Schema v2 renamed `deployed` → `placement.confirmed`; `search_candidates` labeled them `stage='bootcamp_complete'`, `available=true` | **59** leaked trace entries (**33** unique interns); **42** conflicted scheduled interviews (**22** ALPHA across 14 reqs; **20** GAMMA across 15 reqs) | Fix `search_candidates` + deploy state sync |
| RC-5 | PLATFORM | **Engineering Bug** | Dirty/broken payloads, schema v2 drift, 10 mislabeled `interview.feedback_added` events, 351 duplicate IDs, 1,141 out-of-order arrivals | **38** dead-lettered (`15` null `candidate_id`, `10` bad ts, `7` bad account, `6` truncated JSON), `10` mislabeled, `351` dupes | Fixed in this service via canonical v1/v2 adapter, idempotency, DLQ & deterministic state engine |

---

## 1. Account Config Fixes

### RC-1: ALPHA — `timezone` Overwritten to `Asia/Kolkata`
- **What happened:** On `2026-10-26`, `ops-bot` ran a `"bulk template sync"` that changed `account_config/alpha.yaml` `timezone` from `America/Los_Angeles` to `Asia/Kolkata`.
- **Evidence (Agent Traces):** Starting `2026-10-29`, every `check_calendar` tool call returned `"timezone": "Asia/Kolkata"` (30 runs total, e.g., `run_e4212d719eb1` on `R-ALPHA-021`, `run_54896a3df36e` on `R-ALPHA-019`, `run_4da6d76d15ef` on `R-ALPHA-020`).
- **Evidence (Messages):** Partner notices to `alpha-hiring` shifted from 09:00 PT to 09:00 IST — arriving at `20:32–20:49 PDT` (pre-Nov 1 DST) and `19:31–19:50 PST` (post-Nov 1 DST).
  - Pre-Oct 26: **75** notices, **0** at night PT.
  - Post-Oct 26: **145** notices, **65** at night PT (**123** outside Mon–Fri 09:00–18:00 PT including weekends).
- **SQL Verification:**
```sql
SELECT COUNT(*) AS runs, MIN(started_at) AS first_at, MAX(started_at) AS last_at
FROM agent_traces
WHERE account = 'ALPHA'
  AND EXISTS (
    SELECT 1 FROM jsonb_array_elements(tool_calls) tc
    WHERE tc->>'tool' = 'check_calendar'
      AND tc->'output'->>'timezone' <> 'America/Los_Angeles'
  );
-- Result: 30 runs (first 2026-10-29 01:06:55 UTC .. last 2026-11-27 23:08:07 UTC)
```
- **Before / After Proof (`scripts/verify_config_fix.py`):**
  - Current actual ALPHA SLA (Weeks 1–7, 42 non-pending reqs): **24 / 42 = 57.1%**
  - After `alpha.yaml` timezone fix alone (keeping active-deployment bug): **37 / 42 = 88.1%** (+31.0 pts)
  - After BOTH timezone fix AND RC-4 engineering fix: **38 / 42 = 90.5%** (exceeds 90% SLA target)
  - Night-time partner notices: **65 → 0** (and weekend-excluded Mon–Fri off-hours: **123 → 0** when scheduled on weekdays).

### RC-2: BETA — `eligibility.min_sprint_score` Cut from `65` to `40`
- **What happened:** On `2026-07-20`, `rahul.ops` changed `account_config/beta.yaml` `eligibility.min_sprint_score` from `65` to `40` (`"fill BETA backlog faster"`).
- **Evidence (SQL):**
```sql
SELECT deployment_id, candidate_id, start_date, day_90_date, effective_end_date, sprint_score
FROM v_beta_deployment_eval
WHERE NOT is_retained
ORDER BY start_date;
```
- **Exact Churned Deployments (8 total):**
  - `D0009` (`C90009`, score `69`, start `2026-07-15`, ended `2026-08-04`) — the ONLY churned intern `≥ 65`
  - `D0014` (`C90014`, score `44`, start `2026-07-21`, ended `2026-08-10`)
  - `D0020` (`C90020`, score `60`, start `2026-07-22`, ended `2026-09-04`)
  - `D0025` (`C90025`, score `52`, start `2026-07-27`, ended `2026-09-19`)
  - `D0028` (`C90028`, score `53`, start `2026-07-27`, ended `2026-09-11`)
  - `D0021` (`C90021`, score `55`, start `2026-07-30`, ended `2026-09-07`)
  - `D0037` (`C90037`, score `57`, start `2026-08-10`, ended `2026-10-12`)
  - `D0047` (`C90047`, score `45`, start `2026-08-20`, ended `2026-10-22`)
- **Before / After Proof:**
  - `sprint_score < 65`: **6 / 13 = 46.2% retained** (7 churned)
  - `sprint_score >= 65`: **38 / 39 = 97.4% retained** (1 churned — well above 90% target!)

### RC-3: GAMMA — Unapproved WhatsApp Template `interview_reminder_v3`
- **What happened:** On `2026-10-19`, `neha.ops` switched `account_config/gamma.yaml` `messages.reminder_template` from `interview_reminder_v2` to `interview_reminder_v3`. As documented in `gamma.yaml`, only `interview_reminder_v1` and `interview_reminder_v2` are approved by Meta.
- **Evidence (SQL):**
```sql
SELECT template, delivery_status, error, COUNT(*) AS cnt, MIN(sent_at), MAX(sent_at)
FROM messages
WHERE account = 'GAMMA' AND channel = 'whatsapp'
GROUP BY 1, 2, 3;
-- interview_reminder_v2 | delivered | NULL                  | 32
-- interview_reminder_v3 | failed    | template_not_approved | 111 (2026-10-20 .. 2026-11-29)
```
- **Sample Failed Message IDs:** `msg_da0a9c72c8423b` (`C00583`, `R-GAMMA-009`), `msg_7916ff7c32e788` (`C02535`, `R-GAMMA-010`), `msg_8a5970204e4108` (`C01221`, `R-GAMMA-011`).
- **Before / After Proof:**
  - Pre-Oct 19 (Weeks 1–2): **3 / 23 = 13.0%** no-shows
  - Post-Oct 19 (Weeks 3–8, excluding 15 future `2026-11-30` slots): **23 / 115 = 20.0%** no-shows (**33.3%** in Week 8)
  - Rolling back to `interview_reminder_v2` eliminates **111/111** template rejections immediately.

---

## 2. Reproducible Engineering Bug Reports (10-Minute Repro)

### BUG-1 (RC-4): Schema v2 `placement.confirmed` Bypasses `exclude_stages: ['deployed']`
- **Severity:** Critical (affects both ALPHA and GAMMA)
- **Root Cause Evidence:**
  - Schema v2 introduced `placement.confirmed` (replacing `deployed`) and `placement.ended` (replacing `offboarded`) starting `2026-11-02`.
  - The matching agent's `search_candidates` tool did not map `placement.confirmed` to `deployed`. Instead it returned those actively deployed candidates with `stage: "bootcamp_complete"` and `available: true`, bypassing `exclude_stages: ["deployed"]`.
  - Example trace: `C00012` confirmed deployed at GAMMA via `evt_d4874d8868e85ee0ac1e` (`D0149`, `start_date: 2026-11-09`), then returned as `available: true` in ALPHA run `run_cb8e0974d1b7` (`R-ALPHA-029`) and scheduled on `R-ALPHA-040` (`2026-11-19`).
  - Other sample traces: `run_ff7fed21adba` (`GAMMA R-GAMMA-021`, `C01047`), `run_731c6875e952` (`ALPHA R-ALPHA-025`, `C01302`, `C02320`).
  - **Impact:** **59** leaked trace rows (**33** unique candidates); **42** conflicted scheduled interviews (**22** ALPHA across **14** requirements / **15** unique interns; **20** GAMMA across **15** requirements / **15** unique interns).
- **Reproduction Steps (≤ 2 min):**
  1. Run `SELECT t.run_id, t.account, t.requirement_id, c->>'candidate_id' FROM agent_traces t, jsonb_array_elements(t.tool_calls) tc, jsonb_array_elements(tc->'output') c WHERE tc->>'tool'='search_candidates' AND c->>'stage'='bootcamp_complete';`
  2. Cross-check returned `candidate_id` against `v_deployments_unified` where `effective_end_date IS NULL`.
- **Expected Result:** Actively deployed interns (`deployed` OR `placement.confirmed` without `offboarded`/`placement.ended`) are excluded (`available: false`) from ALL other partner searches.
- **Actual Result:** Actively deployed interns are labeled `bootcamp_complete` (`available: true`) and booked for interviews at competing partners.
- **Proposed Fix:**
  1. Update the candidate search index consumer to normalize v2 `placement.confirmed` → `deployed` and `placement.ended` → `offboarded`.
  2. Add a pre-schedule guard checking `v_deployments_unified` for any active deployment before emitting `interview.scheduled`.

### BUG-2 (RC-5): Upstream Schema v2 Mislabeled Events (`interview.feedback_added`) & Dirty Webhook Payloads
- **Severity:** High
- **Root Cause Evidence:**
  - **10** v2 events carry `event_type: "interview.feedback_added"`, yet their payloads are clearly `application.received` (e.g., `evt_2c51aab671e4107e5bb7`, `evt_5982adc2d48dda3e6a44`, `evt_ccfa2d9b0be6dadde574` with `role/university/batch`), `sprint.submitted` (e.g., `evt_8ee3e65785d1fd2a240c`, `evt_09b917921d0634119ce5` with `score`), or `candidate.shortlisted` (`evt_b0bc6b38462ef83a6f21` with `by: matching_agent`).
  - **38** unprocessable events arrived across the 56 daily files (`15` null `candidate_id`, `10` invalid timestamps like `2026-13-01T10:00:00`/`yesterday`/`32/10/2026 10:00`, `7` invalid account typos like `gama`/`DELTA`/`ALPA`, `6` truncated JSON lines).
  - **351** duplicate `event_id` deliveries (exact duplicates, 0 payload diffs) and **1,141** out-of-order arrivals.
  - **1** ALPHA email/WhatsApp reminder delivery failed with `recipient_unreachable` (`2026-10-26`).
- **Reproduction Steps:**
  1. Run `SELECT event_id, raw_payload->'data' FROM raw_events WHERE raw_event_type = 'interview.feedback_added';`
  2. Run `SELECT split_part(error_reason, ':', 1), COUNT(*) FROM dead_letter_events GROUP BY 1;`
- **Expected Result:** Producers emit valid JSON, ISO-8601/epoch-ms timestamps, canonical account codes, non-null `candidate_id`, and accurate `event_type` labels.
- **Actual Result:** Invalid payloads and mislabeled event types hit the webhook directly.
- **Mitigation Deployed Here:** `POST /webhooks/events` normalizes v1/v2, deduplicates idempotently via `event_id`, quarantines bad records to `dead_letter_events` (HTTP 422, zero 500s), preserves mislabeled `interview.feedback_added` without corrupting `candidate_state`, and resolves stage deterministically by `(stage_rank, occurred_at, event_id)`.
- **Proposed Upstream Fix:** Enforce JSON Schema validation at producer boundary and fix the v2 `event_type` enum mapping for `feedback_added`.

---

## 3. All Week-on-Week Moves > 5 Points (SQL-Backed)

| Account | Week | Metric | Value | WoW Δ | Ratio | SQL-Backed Explanation |
|---------|------|--------|-------|-------|-------|------------------------|
| ALPHA | W4 `2026-10-26` | `sla_pct` | 66.67% | **-16.67** | 4/6 | `ops-bot` changed `timezone` to `Asia/Kolkata` on Oct 26; IST-hour slots failed LA business-hour check. |
| ALPHA | W5 `2026-11-02` | `sla_pct` | 16.67% | **-50.00** | 1/6 | Full week on IST timezone + Nov 2 v2 migration leaked deployed interns (`bootcamp_complete`). |
| ALPHA | W6 `2026-11-09` | `sla_pct` | 50.00% | **+33.33** | 3/6 | Partial recovery due to small denominator (6 reqs); both bugs still active. |
| ALPHA | W7 `2026-11-16` | `sla_pct` | 16.67% | **-33.33** | 1/6 | Persistent IST slot scheduling + active-deployment conflicts across 5 of 6 roles. |
| BETA | W2 `2026-10-12` | `retention_pct` | 83.33% | **-16.67** | 5/6 | `D0009` (score 69) exited prior to day 90. |
| BETA | W3 `2026-10-19` | `retention_pct` | 55.56% | **-27.78** | 5/9 | 4 churns (`D0014`, `D0020`, `D0025`, `D0028`) — ALL scored `< 65` after Jul 20 threshold drop. |
| BETA | W4 `2026-10-26` | `retention_pct` | 85.71% | **+30.16** | 6/7 | Higher-scoring cohort; only `D0021` (score 55) churned. |
| BETA | W6 `2026-11-09` | `retention_pct` | 100.00% | **+12.50** | 3/3 | Small cohort (3 deployments), all retained. |
| BETA | W7 `2026-11-16` | `retention_pct` | 83.33% | **-16.67** | 5/6 | `D0047` (score 45, started Aug 20) exited Oct 22 prior to day 90 (`2026-11-18`). |
| BETA | W8 `2026-11-23` | `retention_pct` | 100.00% | **+16.67** | 5/5 | All 5 deployments retained past day 90. |
| GAMMA | W2 `2026-10-12` | `no_show_pct` | 15.38% | **+5.38** | 2/13 | Baseline fluctuation on small denominator (2 vs 1 no-show). |
| GAMMA | W3 `2026-10-19` | `no_show_pct` | 10.00% | **-5.38** | 1/10 | Partial week before `v3` template failure hit full volume (v3 failed starting Oct 20). |
| GAMMA | W4 `2026-10-26` | `no_show_pct` | 17.39% | **+7.39** | 4/23 | First full week with **0** delivered WhatsApp reminders (`template_not_approved`). |
| GAMMA | W6 `2026-11-09` | `no_show_pct` | 23.81% | **+8.42** | 5/21 | Continued unapproved `interview_reminder_v3` failure. |
| GAMMA | W7 `2026-11-16` | `no_show_pct` | 14.29% | **-9.52** | 2/14 | Volume dip (14 vs 21 interviews); underlying reminder outage still active. |
| GAMMA | W8 `2026-11-23` | `no_show_pct` | 33.33% | **+19.05** | 7/21 | Peak no-show spike under sustained reminder outage (111 cumulative failed messages). |
