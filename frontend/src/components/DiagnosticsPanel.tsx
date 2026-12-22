import React, { useState } from 'react'
import { motion } from 'framer-motion'
import { ArrowRight, Bug, FileCode2, ShieldCheck } from 'lucide-react'
import { DashboardPayload } from '../types'

interface Props {
  diagnostics: DashboardPayload['diagnostics']
}

const HUMAN_ROOT_CAUSES: Record<string, { title: string; summary: string; fix: string; impact: string }> = {
  'RC-ALPHA-TZ': {
    title: 'ALPHA: Interviews booked in the wrong timezone',
    summary:
      'On October 26, an automated sync accidentally switched ALPHA from US Pacific Time to India Time. As a result, 24 of 42 roles received late-night interview slots and 65 partner notices went out after hours.',
    impact: '24 roles & 59 slots affected',
    fix: 'Restored US Pacific Time in settings',
  },
  'RC-BETA-SPRINT': {
    title: 'BETA: Minimum test score was lowered too far',
    summary:
      'On July 20, the minimum hiring score was dropped from 65 to 40 to fill open roles faster. Nearly all interns who left early before Day 90 came from the lower-scoring group.',
    impact: '7 of 8 early exits scored below 65',
    fix: 'Restored minimum score to 65',
  },
  'RC-GAMMA-TPL': {
    title: 'GAMMA: WhatsApp reminders stopped sending',
    summary:
      'On October 19, reminder messages switched to a new unapproved WhatsApp template. Every single reminder on that template failed to deliver, driving missed interviews up.',
    impact: '111 reminders failed to deliver',
    fix: 'Switched back to approved template v2',
  },
  'RC-ENG-DEPLOY-LEAK': {
    title: 'Platform Bug: Already-placed interns got booked for new interviews',
    summary:
      'After a November system update changed how placed interns are labeled, the scheduling filter stopped hiding them. Already-working interns were booked into 42 conflicting interviews across ALPHA and GAMMA.',
    impact: '42 conflicting interviews booked',
    fix: 'Engineering patch scheduled within 48 hours',
  },
  'RC-ENG-SCHEMA-V2': {
    title: 'Data Quality: Broken and duplicate updates cleaned up automatically',
    summary:
      'Incoming data included corrupted messages, missing IDs, invalid dates, and repeated copies of the same update. Our safety net now filters duplicates and blocks broken records without crashing.',
    impact: '38+ bad updates blocked, 351 duplicates ignored',
    fix: 'Automatic cleanup & quarantine live',
  },
}

const CLEAN_SETTINGS_CHANGES = [
  { account: 'ALPHA', field: 'Timezone', before: 'Asia/Kolkata', after: 'America/Los_Angeles' },
  { account: 'BETA', field: 'Minimum Score', before: '40', after: '65' },
  { account: 'GAMMA', field: 'WhatsApp Template', before: 'v3 (unapproved)', after: 'v2 (approved)' },
]

export const DiagnosticsPanel: React.FC<Props> = ({ diagnostics }) => {
  const [viewMode, setViewMode] = useState<'after' | 'before'>('after')
  const ba = diagnostics.before_after

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="font-display text-3xl font-semibold text-ink">
            What Went Wrong &amp; How Our Fixes Help
          </h2>
          <p className="text-sm text-umber mt-1">
            Toggle between current actual numbers and projected results once settings and engineering fixes apply.
          </p>
        </div>

        {/* Toggle */}
        <div className="inline-flex p-1 rounded-xl bg-sand border border-borderline">
          {(['before', 'after'] as const).map((mode) => (
            <button
              key={mode}
              onClick={() => setViewMode(mode)}
              className={`relative px-4 py-1.5 text-xs font-sans font-semibold rounded-lg transition-colors ${
                viewMode === mode ? 'text-ink' : 'text-umber hover:text-ink'
              }`}
            >
              {viewMode === mode && (
                <motion.span
                  layoutId="impact-toggle-pill"
                  transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                  className="absolute inset-0 bg-card rounded-lg border border-borderline shadow-sm"
                />
              )}
              <span className="relative z-10">
                {mode === 'before' ? 'Before Fixes (Current)' : 'After Fixes (Projected)'}
              </span>
            </button>
          ))}
        </div>
      </div>

      {/* Before / After Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="editorial-card rounded-2xl p-5 border-t-[3px] border-t-alpha">
          <div className="flex items-center justify-between">
            <span className="text-xs font-sans font-bold text-alpha bg-alpha-soft px-2.5 py-0.5 rounded-full">
              ALPHA · Timezone &amp; Filtering
            </span>
            <span className="text-xs font-sans text-umber">42 roles</span>
          </div>
          <div className="mt-4 flex items-baseline gap-2.5">
            <span className="font-display text-4xl font-semibold tabular-nums text-ink">
              {viewMode === 'before' ? `${ba.ALPHA.current_pct}%` : `${ba.ALPHA.after_both_fixes_pct}%`}
            </span>
            <span className="text-xs font-sans text-umber">
              {viewMode === 'before'
                ? `${ba.ALPHA.current_met} of ${ba.ALPHA.eligible} on time`
                : `${ba.ALPHA.after_both_fixes_met} of ${ba.ALPHA.eligible} on time`}
            </span>
          </div>
          <p className="text-xs text-umber mt-2 leading-relaxed">
            {viewMode === 'before'
              ? `${ba.ALPHA.partner_off_hours_before} notices went out outside US business hours because of the wrong timezone.`
              : `Fixing the timezone alone lifts on-time rate to ${ba.ALPHA.after_config_fix_pct}%; fixing already-placed bookings brings it to ${ba.ALPHA.after_both_fixes_pct}%.`}
          </p>
        </div>

        <div className="editorial-card rounded-2xl p-5 border-t-[3px] border-t-beta">
          <div className="flex items-center justify-between">
            <span className="text-xs font-sans font-bold text-beta bg-beta-soft px-2.5 py-0.5 rounded-full">
              BETA · Minimum Test Score
            </span>
            <span className="text-xs font-sans text-umber">Score 65+</span>
          </div>
          <div className="mt-4 flex items-baseline gap-2.5">
            <span className="font-display text-4xl font-semibold tabular-nums text-ink">
              {viewMode === 'before'
                ? `${ba.BETA.lt65_retention_pct ?? 0}%`
                : `${ba.BETA.ge65_retention_pct ?? 0}%`}
            </span>
            <span className="text-xs font-sans text-umber">
              {viewMode === 'before'
                ? `below 65 (${ba.BETA.lt65_total - ba.BETA.lt65_churned} of ${ba.BETA.lt65_total} stayed)`
                : `65+ score (${ba.BETA.ge65_total - ba.BETA.ge65_churned} of ${ba.BETA.ge65_total} stayed)`}
            </span>
          </div>
          <p className="text-xs text-umber mt-2 leading-relaxed">
            {viewMode === 'before'
              ? `${ba.BETA.lt65_churned} of ${ba.BETA.lt65_churned + ba.BETA.ge65_churned} early exits scored below 65.`
              : `Keeping the minimum score at 65 holds Day-90 retention well above the 90% goal.`}
          </p>
        </div>

        <div className="editorial-card rounded-2xl p-5 border-t-[3px] border-t-gamma">
          <div className="flex items-center justify-between">
            <span className="text-xs font-sans font-bold text-gamma bg-gamma-soft px-2.5 py-0.5 rounded-full">
              GAMMA · WhatsApp Reminders
            </span>
            <span className="text-xs font-sans text-umber">v3 → v2</span>
          </div>
          <div className="mt-4 flex items-baseline gap-2.5">
            <span className="font-display text-4xl font-semibold tabular-nums text-ink">
              {viewMode === 'before' ? `${ba.GAMMA.v3_failed}` : '0'}
            </span>
            <span className="text-xs font-sans text-umber">
              {viewMode === 'before' ? 'failed reminders' : 'blocked reminders'}
            </span>
          </div>
          <p className="text-xs text-umber mt-2 leading-relaxed">
            {viewMode === 'before'
              ? `Missed interviews jumped from ${ba.GAMMA.pre_change_noshow_pct}% to ${ba.GAMMA.post_change_noshow_pct}% after reminders stopped sending.`
              : `Restoring approved template v2 immediately gets reminders sending again (${ba.GAMMA.v2_delivered} delivered previously).`}
          </p>
        </div>
      </div>

      {/* Root cause cards */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {diagnostics.root_causes.map((rc) => {
          const isConfig = rc.kind === 'config_fix'
          const human = HUMAN_ROOT_CAUSES[rc.id]
          return (
            <div key={rc.id} className="editorial-card rounded-2xl p-5 flex flex-col justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2 mb-2.5">
                  <span
                    className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-sans font-semibold ${
                      isConfig ? 'bg-beta-soft text-beta' : 'bg-gamma-soft text-crimson'
                    }`}
                  >
                    {isConfig ? <FileCode2 className="w-3 h-3" /> : <Bug className="w-3 h-3" />}
                    {isConfig ? 'Fixed in Settings' : 'Needs Engineering Fix'}
                  </span>
                </div>
                <h3 className="font-display text-lg font-semibold text-ink">
                  {human?.title ?? rc.title}
                </h3>
                <p className="text-sm text-umber mt-1.5 leading-relaxed">
                  {human?.summary ?? rc.summary}
                </p>
              </div>
              <div className="pt-3 border-t border-borderline flex flex-wrap items-center justify-between gap-2 text-xs font-sans">
                <span className="text-crimson font-semibold">{human?.impact ?? rc.impact_metric}</span>
                <span className="inline-flex items-center gap-1 font-medium text-ink">
                  <ShieldCheck className="w-3.5 h-3.5 text-beta shrink-0" />
                  {human?.fix ?? rc.fix}
                </span>
              </div>
            </div>
          )
        })}
      </div>

      {/* Settings Changed Today Table (always populated cleanly) */}
      <div className="editorial-card rounded-2xl p-5">
        <p className="text-xs font-sans font-semibold text-ink mb-3">
          Settings Updated Today
        </p>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-borderline text-[11px] font-sans font-semibold uppercase tracking-wider text-umber">
                <th className="py-2 pr-4">Partner</th>
                <th className="py-2 pr-4">Setting</th>
                <th className="py-2 pr-4">Previous</th>
                <th className="py-2" />
                <th className="py-2">New Value</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline/60 text-xs">
              {CLEAN_SETTINGS_CHANGES.map((d) => (
                <tr key={`${d.account}-${d.field}`}>
                  <td className="py-2.5 pr-4 font-sans font-bold text-ink">{d.account}</td>
                  <td className="py-2.5 pr-4 font-sans text-umber">{d.field}</td>
                  <td className="py-2.5 pr-4">
                    <span className="px-2 py-0.5 rounded bg-gamma-soft text-crimson line-through font-mono">
                      {d.before}
                    </span>
                  </td>
                  <td className="py-2.5 px-2 text-umber">
                    <ArrowRight className="w-3.5 h-3.5" />
                  </td>
                  <td className="py-2.5">
                    <span className="px-2 py-0.5 rounded bg-beta-soft text-beta font-semibold font-mono">
                      {d.after}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  )
}
