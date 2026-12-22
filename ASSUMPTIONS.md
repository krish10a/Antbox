# Assumptions Log

Every decision where `contracts.md` or the source pack was silent or ambiguous, with a 1-line rationale.

1. **Out-of-order stage resolution (`candidate_state`):** Winner is highest `(stage_rank DESC, occurred_at DESC, event_id DESC)` — guarantees 100% identical state regardless of replay order or arrival time.
2. **Canonical stage rank order:** `application_received (1) < sprint_submitted (2) < shortlisted (3) < interview_scheduled (4) < interview_attended (5) < offer_sent (6) < deployed (7) < offboarded (8)` — mirrors the linear candidate lifecycle.
3. **Schema v2 mapping:** Mapped `application.received`, `sprint.submitted`, `candidate.shortlisted`, `interview.scheduled`, `interview.completed`, `offer.sent`, `placement.confirmed`, `placement.ended` to canonical v1 names, and uppercased `account_code` (`alpha`/`beta`/`gamma`) — aligns both event formats on one SLA model.
4. **Mislabeled `interview.feedback_added` events (10 rows):** Stored in `raw_events` with `canonical_event_type = 'interview_feedback_added'` without advancing `candidate_state` — preserves auditability without guessing/mutating upstream intent.
5. **Invalid/unparseable payloads (38 rows):** Rejected with HTTP `422` and quarantined idempotently in `dead_letter_events` (deduped by SHA-256 of raw payload) — prevents silent drops, crashes, or DLQ inflation on repeated replay.
6. **ALPHA duplicate/rescheduled interviews:** Latest `interview_scheduled` event by `(occurred_at DESC, event_id DESC)` per `(candidate_id, requirement_id)` is used — matches contract rule "latest by when it happened, not by when it arrived".
7. **ALPHA 5-business-day deadline:** Computed in `America/Los_Angeles` via `add_business_days_tz(raised_at, 5, 'America/Los_Angeles')`, skipping Sat/Sun and preserving local wall-clock time across the Nov 1 US DST transition — matches contract rule verbatim.
8. **ALPHA interview slot hours (`09:00` to `17:00`):** Treated as start time `>= 09:00` and `< 17:00` Mon–Fri in `America/Los_Angeles` — standard interview slot window ensures a 45-min call finishes by 17:00.
9. **ALPHA pending cutoff:** `end of data` = `MAX(occurred_at)` across `raw_events` (`2026-11-29T16:28:53Z`) — marks all 6 Week-8 ALPHA requirements (`2026-11-23`) as pending and excludes them from the denominator.
10. **Active deployment overlap check:** A candidate is active at another partner on `sched_local_date` if `start_date <= sched_local_date` and `(effective_end_date IS NULL OR effective_end_date > sched_local_date)` — unifies `deployments.csv` snapshot with post-2026-10-04 `deployed`/`offboarded` events.
11. **BETA day-90 retention boundary:** Retained iff `effective_end_date IS NULL OR effective_end_date > (start_date + 90)` — directly implements "had not ended on or before day 90".
12. **GAMMA 8-week reporting window:** `v_gamma_weekly_sla` covers strictly `2026-10-05` through `2026-11-29`; 15 future interviews with `slot_start` in week `2026-11-30` are excluded — prevents unelapsed future slots from inflating no-show rates.
13. **Digest "working hours" (>48h stuck):** Defined as Mon–Fri 24h/day (weekends Sat/Sun excluded), evaluated against `as_of = MAX(occurred_at)` (`2026-11-29`) — yields reproducible stuck-duration numbers across machines.
14. **Digest off-hours messages:** Defined as outside Mon–Fri `09:00–18:00` in each message's `recipient_timezone` via Python `zoneinfo` — catches both overnight IST-to-PT shifts and weekend sends.
15. **LLM grounding enforcement:** Every candidate/requirement/deployment/message ID, ISO date, standalone number, and capitalized person-like name in an LLM summary must exist verbatim in DB `facts` — guarantees zero hallucinated or rounded figures.
