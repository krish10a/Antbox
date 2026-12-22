# Account Config Changes

All changes below were applied to the working YAMLs in `account_config/`. Originals remain untouched in `data/pack/account_config_original/` for diffing and auditability.

## 1. `account_config/alpha.yaml`
- **Field:** `timezone`
- **Before:** `Asia/Kolkata`
- **After:** `America/Los_Angeles`
- **Why:** On `2026-10-26`, `ops-bot` ran a "bulk template sync" that silently overwrote ALPHA's timezone from `America/Los_Angeles` to `Asia/Kolkata`. Every subsequent `check_calendar` agent call (30 runs from `2026-10-29` onward) scheduled interviews in IST working hours (middle of the night Pacific Time) and sent partner notices at 09:00 IST instead of 09:00 PT.
- **Note:** This YAML rollback fixes future timezone scheduling and partner notice timing. Separately, already-deployed candidates leaking into ALPHA interviews require an engineering fix to `search_candidates` (see `DIAGNOSIS.md`).

## 2. `account_config/beta.yaml`
- **Field:** `eligibility.min_sprint_score`
- **Before:** `40`
- **After:** `65`
- **Why:** On `2026-07-20`, `rahul.ops` lowered `min_sprint_score` from `65` to `40` to fill the BETA backlog faster. In `deployments.csv` + post-snapshot offboarding events, interns scoring `< 65` accounted for almost all early churn prior to day 90, pulling BETA retention below the 90% contract SLA. Restoring `65` protects day-90 retention.

## 3. `account_config/gamma.yaml`
- **Field:** `messages.reminder_template`
- **Before:** `interview_reminder_v3`
- **After:** `interview_reminder_v2`
- **Why:** On `2026-10-19`, `neha.ops` switched GAMMA's WhatsApp reminder template to `interview_reminder_v3`, which is NOT approved by Meta (only `interview_reminder_v1` and `interview_reminder_v2` are approved). Starting `2026-10-20`, all **111** GAMMA WhatsApp reminders failed with `error: template_not_approved`, driving no-shows above the 10% contract ceiling. Rolling back to `interview_reminder_v2` immediately restores reminder delivery.

## Verification
Run `python scripts/verify_config_fix.py` to assert all YAML values and print quantitative PostgreSQL before/after impact.
