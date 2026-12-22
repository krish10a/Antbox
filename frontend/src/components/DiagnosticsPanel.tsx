import React, { useState } from 'react'
import { motion } from 'framer-motion'
import { ArrowRight, Bug, FileCode2, ShieldCheck } from 'lucide-react'
import { DashboardPayload } from '../types'

interface Props {
  diagnostics: DashboardPayload['diagnostics']
}

export const DiagnosticsPanel: React.FC<Props> = ({ diagnostics }) => {
  const [viewMode, setViewMode] = useState<'after' | 'before'>('after')
  const ba = diagnostics.before_after

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-wider text-umber">
            Forensic Diagnosis &amp; Config Impact
          </p>
          <h2 className="font-display text-3xl font-semibold text-ink mt-0.5">
            Root Causes &amp; Verified Before / After Proof
          </h2>
        </div>

        {/* Shared-layout animated toggle */}
        <div className="inline-flex p-1 rounded-xl bg-sand border border-borderline">
          {(['before', 'after'] as const).map((mode) => (
            <button
              key={mode}
              onClick={() => setViewMode(mode)}
              className={`relative px-4 py-1.5 text-xs font-mono font-medium rounded-lg transition-colors ${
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
                {mode === 'before' ? 'Before Fixes (Actual)' : 'After YAML + Eng Fixes'}
              </span>
            </button>
          ))}
        </div>
      </div>

      {/* Before / After Comparison Strip */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="editorial-card rounded-2xl p-5 border-t-[3px] border-t-alpha">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono font-semibold text-alpha bg-alpha-soft px-2.5 py-0.5 rounded-full">
              ALPHA · Timezone + Filter
            </span>
            <span className="text-[11px] font-mono text-umber">42 reqs</span>
          </div>
          <div className="mt-4 flex items-baseline gap-2.5">
            <span className="font-display text-4xl font-semibold tabular-nums text-ink">
              {viewMode === 'before' ? `${ba.ALPHA.current_pct}%` : `${ba.ALPHA.after_both_fixes_pct}%`}
            </span>
            <span className="text-xs font-mono text-umber">
              {viewMode === 'before'
                ? `${ba.ALPHA.current_met}/${ba.ALPHA.eligible} met`
                : `${ba.ALPHA.after_both_fixes_met}/${ba.ALPHA.eligible} met`}
            </span>
          </div>
          <p className="text-xs text-umber mt-2 leading-relaxed">
            {viewMode === 'before'
              ? `${ba.ALPHA.partner_off_hours_before} off-hours partner notices (65 at night PT) after ops-bot overwrote timezone to Asia/Kolkata.`
              : `Config fix alone lifts SLA to ${ba.ALPHA.after_config_fix_pct}% (${ba.ALPHA.after_config_fix_met}/${ba.ALPHA.eligible}); adding RC-4 patch reaches ${ba.ALPHA.after_both_fixes_pct}%.`}
          </p>
        </div>

        <div className="editorial-card rounded-2xl p-5 border-t-[3px] border-t-beta">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono font-semibold text-beta bg-beta-soft px-2.5 py-0.5 rounded-full">
              BETA · Sprint Threshold
            </span>
            <span className="text-[11px] font-mono text-umber">min 65</span>
          </div>
          <div className="mt-4 flex items-baseline gap-2.5">
            <span className="font-display text-4xl font-semibold tabular-nums text-ink">
              {viewMode === 'before'
                ? `${ba.BETA.lt65_retention_pct ?? 0}%`
                : `${ba.BETA.ge65_retention_pct ?? 0}%`}
            </span>
            <span className="text-xs font-mono text-umber">
              {viewMode === 'before'
                ? `score <65 (${ba.BETA.lt65_total - ba.BETA.lt65_churned}/${ba.BETA.lt65_total})`
                : `score ≥65 (${ba.BETA.ge65_total - ba.BETA.ge65_churned}/${ba.BETA.ge65_total})`}
            </span>
          </div>
          <p className="text-xs text-umber mt-2 leading-relaxed">
            {viewMode === 'before'
              ? `${ba.BETA.lt65_churned} of ${ba.BETA.lt65_churned + ba.BETA.ge65_churned} churned interns entered below sprint score 65 after Jul 20 change.`
              : `Restoring min_sprint_score: 65 keeps cohort retention well above the 90% contract target.`}
          </p>
        </div>

        <div className="editorial-card rounded-2xl p-5 border-t-[3px] border-t-gamma">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono font-semibold text-gamma bg-gamma-soft px-2.5 py-0.5 rounded-full">
              GAMMA · WhatsApp Template
            </span>
            <span className="text-[11px] font-mono text-umber">v3 → v2</span>
          </div>
          <div className="mt-4 flex items-baseline gap-2.5">
            <span className="font-display text-4xl font-semibold tabular-nums text-ink">
              {viewMode === 'before' ? `${ba.GAMMA.v3_failed}` : '0'}
            </span>
            <span className="text-xs font-mono text-umber">
              {viewMode === 'before' ? 'failed reminders' : 'template rejections'}
            </span>
          </div>
          <p className="text-xs text-umber mt-2 leading-relaxed">
            {viewMode === 'before'
              ? `100% of v3 reminders failed (template_not_approved). No-shows rose from ${ba.GAMMA.pre_change_noshow_pct}% to ${ba.GAMMA.post_change_noshow_pct}% post-Oct 19.`
              : `Rolled back to approved interview_reminder_v2 (${ba.GAMMA.v2_delivered} previously delivered cleanly).`}
          </p>
        </div>
      </div>

      {/* Root cause list */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {diagnostics.root_causes.map((rc) => {
          const isConfig = rc.kind === 'config_fix'
          return (
            <div key={rc.id} className="editorial-card rounded-2xl p-5 flex flex-col justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2 mb-2.5">
                  <span
                    className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-mono font-semibold ${
                      isConfig
                        ? 'bg-beta-soft text-beta'
                        : 'bg-gamma-soft text-crimson'
                    }`}
                  >
                    {isConfig ? <FileCode2 className="w-3 h-3" /> : <Bug className="w-3 h-3" />}
                    {isConfig ? 'CONFIG FIX APPLIED' : 'ENGINEERING BUG'}
                  </span>
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-sand text-umber">
                    {rc.account} · {rc.id}
                  </span>
                </div>
                <h3 className="font-display text-lg font-semibold text-ink">{rc.title}</h3>
                <p className="text-sm text-umber mt-1.5 leading-relaxed">{rc.summary}</p>
              </div>
              <div className="pt-3 border-t border-borderline flex flex-wrap items-center justify-between gap-2 text-xs">
                <span className="font-mono text-crimson font-medium">{rc.impact_metric}</span>
                <span className="inline-flex items-center gap-1 font-medium text-ink">
                  <ShieldCheck className="w-3.5 h-3.5 text-beta shrink-0" />
                  <span className="truncate max-w-[260px]">{rc.fix}</span>
                </span>
              </div>
            </div>
          )
        })}
      </div>

      {/* Exact YAML Diff Table */}
      <div className="editorial-card rounded-2xl p-5">
        <p className="text-xs font-mono uppercase tracking-wider text-umber mb-3">
          Verified `account_config/*.yaml` Diff (Original → Patched)
        </p>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-borderline text-[11px] font-mono uppercase tracking-wider text-umber">
                <th className="py-2 pr-4">Account</th>
                <th className="py-2 pr-4">Field</th>
                <th className="py-2 pr-4">Original Value</th>
                <th className="py-2" />
                <th className="py-2">Fixed Value</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline/60 font-mono text-xs">
              {diagnostics.config_diffs.map((d) => (
                <tr key={`${d.account}-${d.field}`}>
                  <td className="py-2.5 pr-4 font-semibold text-ink">{d.account}</td>
                  <td className="py-2.5 pr-4 text-umber">{d.field}</td>
                  <td className="py-2.5 pr-4">
                    <span className="px-2 py-0.5 rounded bg-gamma-soft text-crimson line-through">
                      {String(d.before)}
                    </span>
                  </td>
                  <td className="py-2.5 px-2 text-umber">
                    <ArrowRight className="w-3.5 h-3.5" />
                  </td>
                  <td className="py-2.5">
                    <span className="px-2 py-0.5 rounded bg-beta-soft text-beta font-semibold">
                      {String(d.after)}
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
