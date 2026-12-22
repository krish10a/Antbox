import React, { useState } from 'react'
import { motion } from 'framer-motion'
import { Clock, RefreshCw, ShieldCheck, Users, AlertOctagon } from 'lucide-react'
import { DigestPayload } from '../types'

interface Props {
  digest: DigestPayload
  apiBase: string
  onRefresh: (next: DigestPayload) => void
}

type DigestTab = 'stuck' | 'dual' | 'off_hours'

export const DigestPanel: React.FC<Props> = ({ digest, apiBase, onRefresh }) => {
  const [tab, setTab] = useState<DigestTab>('dual')
  const [loading, setLoading] = useState(false)

  const handleRefresh = async () => {
    setLoading(true)
    try {
      const resp = await fetch(`${apiBase}/api/digest/refresh?use_llm=false`, { method: 'POST' })
      if (resp.ok) {
        onRefresh(await resp.json())
      }
    } finally {
      setLoading(false)
    }
  }

  const tabs: Array<{ id: DigestTab; label: string; count: number; color: string; bg: string; icon: React.ReactNode }> = [
    {
      id: 'stuck',
      label: 'Stuck >48h',
      count: digest.counts.stuck_over_48h_total,
      color: '#D9820B',
      bg: '#FEF3C7',
      icon: <Clock className="w-3.5 h-3.5" />,
    },
    {
      id: 'dual',
      label: 'Dual-Account',
      count: digest.counts.dual_account_total,
      color: '#7C3AED',
      bg: '#F3E8FF',
      icon: <Users className="w-3.5 h-3.5" />,
    },
    {
      id: 'off_hours',
      label: 'Off-Hours Messages',
      count: digest.counts.off_hours_messages_total,
      color: '#C81E4B',
      bg: '#FFE4EA',
      icon: <AlertOctagon className="w-3.5 h-3.5" />,
    },
  ]

  return (
    <section className="editorial-card rounded-2xl p-6 space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-wider text-umber">
            Live Operational Digest · As of {digest.as_of_date}
          </p>
          <h2 className="font-display text-3xl font-semibold text-ink mt-0.5">
            Daily Deployment Desk Briefing
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-mono font-semibold bg-beta-soft text-beta border border-beta/25">
            <ShieldCheck className="w-3.5 h-3.5" />
            DB Grounded
          </span>
          <span className="px-3 py-1 rounded-full text-xs font-mono font-medium bg-sand text-ink border border-borderline uppercase">
            Provider: {digest.provider}
          </span>
          <button
            onClick={handleRefresh}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-mono font-medium bg-card hover:bg-sand text-ink border border-borderline transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Summary Prose Box */}
      <div className="rounded-xl bg-sand/75 border border-borderline p-4">
        <pre className="whitespace-pre-wrap font-sans text-sm text-ink leading-relaxed">
          {digest.summary}
        </pre>
        <p className="mt-3 pt-2.5 border-t border-borderline/80 text-[11px] font-mono text-umber">
          Rules: {digest.working_hours_rule} · Messages: {digest.message_hours_rule}
        </p>
      </div>

      {/* Animated Category Tabs */}
      <div className="flex flex-wrap gap-2">
        {tabs.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`relative inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-mono font-semibold border transition-colors ${
              tab === t.id ? 'border-transparent text-ink' : 'border-borderline bg-card text-umber hover:text-ink'
            }`}
          >
            {tab === t.id && (
              <motion.span
                layoutId="digest-tab-pill"
                transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                className="absolute inset-0 rounded-xl border shadow-sm"
                style={{ backgroundColor: t.bg, borderColor: `${t.color}44` }}
              />
            )}
            <span className="relative z-10 flex items-center gap-2" style={tab === t.id ? { color: t.color } : undefined}>
              {t.icon}
              {t.label}
              <span className="px-1.5 py-0.5 rounded-md bg-card/90 text-ink tabular-nums text-[11px]">
                {t.count}
              </span>
            </span>
          </button>
        ))}
      </div>

      {/* Tab Content */}
      <div className="rounded-xl border border-borderline bg-card overflow-x-auto max-h-[320px] overflow-y-auto">
        {tab === 'stuck' && (
          <table className="w-full text-left border-collapse">
            <thead className="sticky top-0 bg-sand border-b border-borderline">
              <tr className="text-[11px] font-mono uppercase tracking-wider text-umber">
                <th className="px-4 py-2.5">Candidate</th>
                <th className="px-4 py-2.5">Account</th>
                <th className="px-4 py-2.5">Requirement</th>
                <th className="px-4 py-2.5">Stage</th>
                <th className="px-4 py-2.5">Since</th>
                <th className="px-4 py-2.5 text-right">Working Hours</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline/60 font-mono text-xs">
              {digest.stuck_over_48h_sample.map((s, idx) => (
                <tr key={`${s.candidate_id}-${s.requirement_id}-${idx}`} className="hover:bg-sand/40">
                  <td className="px-4 py-2.5 font-semibold text-ink">{s.candidate_id}</td>
                  <td className="px-4 py-2.5">{s.account}</td>
                  <td className="px-4 py-2.5 text-umber">{s.requirement_id ?? '—'}</td>
                  <td className="px-4 py-2.5">
                    <span className="px-2 py-0.5 rounded-full bg-amber-100 text-marigold text-[11px]">
                      {s.stage}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 text-umber tabular-nums">{s.since_date}</td>
                  <td className="px-4 py-2.5 text-right font-semibold text-marigold tabular-nums">
                    {s.working_hours_stuck.toFixed(1)}h
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {tab === 'dual' && (
          <table className="w-full text-left border-collapse">
            <thead className="sticky top-0 bg-sand border-b border-borderline">
              <tr className="text-[11px] font-mono uppercase tracking-wider text-umber">
                <th className="px-4 py-2.5">Candidate</th>
                <th className="px-4 py-2.5">Accounts</th>
                <th className="px-4 py-2.5">Status Details</th>
                <th className="px-4 py-2.5 text-right">Risk Flag</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline/60 font-mono text-xs">
              {digest.dual_account_candidates.map((d) => (
                <tr key={d.candidate_id} className="hover:bg-sand/40">
                  <td className="px-4 py-2.5 font-semibold text-ink">{d.candidate_id}</td>
                  <td className="px-4 py-2.5">{d.accounts.join(' + ')}</td>
                  <td className="px-4 py-2.5 text-umber">{d.details.join(', ')}</td>
                  <td className="px-4 py-2.5 text-right">
                    {d.has_active_deployment ? (
                      <span className="px-2 py-0.5 rounded-full bg-gamma-soft text-crimson font-semibold text-[11px]">
                        ACTIVE DEPLOYMENT
                      </span>
                    ) : (
                      <span className="px-2 py-0.5 rounded-full bg-purple-100 text-plum text-[11px]">
                        MULTI-PIPELINE
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {tab === 'off_hours' && (
          <table className="w-full text-left border-collapse">
            <thead className="sticky top-0 bg-sand border-b border-borderline">
              <tr className="text-[11px] font-mono uppercase tracking-wider text-umber">
                <th className="px-4 py-2.5">Message ID</th>
                <th className="px-4 py-2.5">Account / Recipient</th>
                <th className="px-4 py-2.5">Template</th>
                <th className="px-4 py-2.5">Local Time</th>
                <th className="px-4 py-2.5">Timezone</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline/60 font-mono text-xs">
              {digest.off_hours_messages_sample.map((m) => (
                <tr key={m.message_id} className="hover:bg-sand/40">
                  <td className="px-4 py-2.5 font-semibold text-ink">{m.message_id}</td>
                  <td className="px-4 py-2.5">
                    {m.account} → {m.recipient_id}
                  </td>
                  <td className="px-4 py-2.5 text-umber">{m.template}</td>
                  <td className="px-4 py-2.5 text-crimson font-semibold tabular-nums">
                    {m.sent_local.slice(0, 16).replace('T', ' ')}
                  </td>
                  <td className="px-4 py-2.5 text-umber">{m.recipient_timezone}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  )
}
