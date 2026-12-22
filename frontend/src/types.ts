export type AccountKey = 'ALPHA' | 'BETA' | 'GAMMA'

export interface AlphaWeek {
  week_num: number
  week_start: string
  week_end: string
  eligible_requirements: number
  pending_requirements: number
  met_requirements: number
  sla_pct: number | null
  target_pct: number
  wow_delta_pts: number | null
}

export interface BetaWeek {
  week_num: number
  week_start: string
  week_end: string
  day90_cohort_size: number
  retained_deployments: number
  churned_deployments: number
  retention_pct: number | null
  target_pct: number
  wow_delta_pts: number | null
}

export interface GammaWeek {
  week_num: number
  week_start: string
  week_end: string
  total_interviews: number
  attended_interviews: number
  no_show_interviews: number
  no_show_pct: number | null
  target_max_pct: number
  wow_delta_pts: number | null
}

export interface DeadLetterItem {
  id: number
  received_at: string
  error_reason: string
  schema_version_detected: string | null
  event_id_detected: string | null
  source_file: string | null
  raw_preview: string
}

export interface RootCause {
  id: string
  account: string
  kind: 'config_fix' | 'engineering_bug'
  severity: 'critical' | 'high' | 'medium'
  title: string
  summary: string
  impact_metric: string
  fix: string
}

export interface SwingItem {
  account: AccountKey
  week_num: number
  week_start: string
  metric_name: string
  metric_pct: number
  wow_delta_pts: number
  num: number
  den: number
  explanation: string
}

export interface DigestPayload {
  as_of_date: string
  provider: string
  db_grounded: boolean
  summary: string
  fallback_notes: string[]
  working_hours_rule: string
  message_hours_rule: string
  counts: {
    stuck_over_48h_total: number
    stuck_by_account: Record<string, number>
    dual_account_total: number
    dual_account_with_active_deployment: number
    off_hours_messages_total: number
    off_hours_partner_notices: number
    failed_messages_total: number
  }
  stuck_over_48h_sample: Array<{
    candidate_id: string
    account: string
    requirement_id: string | null
    stage: string
    since_date: string
    working_hours_stuck: number
  }>
  dual_account_candidates: Array<{
    candidate_id: string
    accounts: string[]
    account_count: number
    has_active_deployment: boolean
    details: string[]
  }>
  off_hours_messages_sample: Array<{
    message_id: string
    account: string
    recipient_type: string
    recipient_id: string
    template: string
    sent_local: string
    local_date: string
    local_hour: number
    recipient_timezone: string
    delivery_status: string
  }>
}

export interface DashboardPayload {
  health: {
    raw_events: number
    dead_letter_events: number
    candidate_state_rows: number
    schema_split: Array<{ schema_version: string; cnt: number }>
  }
  sla: {
    ALPHA: AlphaWeek[]
    BETA: BetaWeek[]
    GAMMA: GammaWeek[]
  }
  hand_checks: {
    ALPHA: { week_start: string; rows: Array<Record<string, unknown>> }
    BETA: { week_start: string; rows: Array<Record<string, unknown>> }
    GAMMA: { week_start: string; rows: Array<Record<string, unknown>> }
  }
  dead_letters: {
    total: number
    by_category: Array<{ category: string; cnt: number }>
    items: DeadLetterItem[]
  }
  digest: DigestPayload
  diagnostics: {
    root_causes: RootCause[]
    config_diffs: Array<{ account: string; field: string; before: unknown; after: unknown }>
    before_after: {
      ALPHA: {
        current_met: number
        eligible: number
        current_pct: number
        after_config_fix_met: number
        after_config_fix_pct: number
        after_both_fixes_met: number
        after_both_fixes_pct: number
        partner_off_hours_before: number
        partner_off_hours_after: number
      }
      BETA: {
        lt65_total: number
        lt65_churned: number
        lt65_retention_pct: number | null
        ge65_total: number
        ge65_churned: number
        ge65_retention_pct: number | null
      }
      GAMMA: {
        v3_failed: number
        v2_delivered: number
        pre_change_noshow_pct: number | null
        post_change_noshow_pct: number | null
        expected_failed_after_rollback: number
      }
    }
    conflicted_interviews: Array<Record<string, unknown>>
    swings: SwingItem[]
  }
}
