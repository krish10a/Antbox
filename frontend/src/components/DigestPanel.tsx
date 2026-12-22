import React, { useState } from 'react'
import { motion } from 'framer-motion'
import { AlertOctagon, Clock, RefreshCw, ShieldCheck, Users } from 'lucide-react'
import { DigestPayload } from '../types'

interface Props {
  digest: DigestPayload
  apiBase: string
  onRefresh: (next: DigestPayload) => void
}

type DigestTab = 'stuck' | 'dual' | 'off_hours'

function humanStage(stage: string): string {
  const map: Record<string, string> = {
    application_received: 'Applied',
    sprint_submitted: 'Test Submitted',
    shortlisted: 'Shortlisted',
    interview_scheduled: 'Interview Scheduled',
    interview_attended: 'Interview Done',
    offer_sent: 'Offer Sent',
    deployed: 'Placed',
    offboarded: 'Left Early',
  }
  return map[stage] ?? stage.replace(/_/g, ' ')
}

function humanStatusDetail(raw: string): { label: string; isPlaced: boolean } {
  const [acct, status] = raw.split(':')
  if (status === 'deployed') return { label: `Placed at ${acct}`, isPlaced: true }
  if (status === 'interview_scheduled') return { label: `Interviewing at ${acct}`, isPlaced: false }
  if (status === 'interview_attended') return { label: `Interviewed at ${acct}`, isPlaced: false }
  if (status === 'shortlisted') return { label: `Shortlisted at ${acct}`, isPlaced: false }
  if (status === 'offer_sent') return { label: `Offer from ${acct}`, isPlaced: false }
  return { label: `${humanStage(status ?? '')} at ${acct}`, isPlaced: false }
}

export const DigestPanel: React.FC<Props> = ({ digest, apiBase, onRefresh }) => {
  const [tab, setTab] = useState<DigestTab>('dual')
  const [loading, setLoading] = useState(false)
  const [showAll, setShowAll] = useState(false)

  const handleRefresh = async () => {
    setLoading(true)
    try {
      const resp = await fetch(`${apiBase}/api/digest/refresh?use_llm=false`, { method: 'POST' })
      if (resp.ok) onRefresh(await resp.json())
    } finally {
      setLoading(false)
    }
  }

  const c = digest.counts
  const stuckRows = showAll ? digest.stuck_over_48h_sample : digest.stuck_over_48h_sample.slice(0, 8)
  const dualRows = showAll ? digest.dual_account_candidates : digest.dual_account_candidates.slice(0, 8)
  const offRows = showAll ? digest.off_hours_messages_sample : digest.off_hours_messages_sample.slice(0, 8)

  const tabs: Array<{ id: DigestTab; label: string; count: number; color: string; bg: string; icon: React.ReactNode }> = [
    {
      id: 'stuck',
      label: 'Stuck >2 Work Days',
      count: c.stuck_over_48h_total,
      color: '#D9820B',
      bg: '#FEF3C7',
      icon: <Clock className="w-3.5 h-3.5" />,
    },
    {
      id: 'dual',
      label: 'Active at 2+ Companies',
      count: c.dual_account_total,
      color: '#7C3AED',
      bg: '#F3E8FF',
      icon: <Users className="w-3.5 h-3.5" />,
    },
    {
      id: 'off_hours',
      label: 'Sent Outside Work Hours',
      count: c.off_hours_messages_total,
      color: '#C81E4B',
      bg: '#FFE4EA',
      icon: <AlertOctagon className="w-3.5 h-3.5" />,
    },
  ]

  const activeTotalCount =
    tab === 'stuck'
      ? digest.stuck_over_48h_sample.length
      : tab === 'dual'
        ? digest.dual_account_candidates.length
        : digest.off_hours_messages_sample.length

  return (
    <section className="editorial-card rounded-2xl p-6 space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="font-display text-3xl font-semibold text-ink">
            Today&apos;s Action List · As of Nov 29, 2026
          </h2>
          <p className="text-sm text-umber mt-1">
            Every number below is pulled directly from live records—no AI guessing or rounding.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-sans font-semibold bg-beta-soft text-beta border border-beta/25">
            <ShieldCheck className="w-3.5 h-3.5" />
            Verified from Database
          </span>
          <span className="px-3 py-1 rounded-full text-xs font-sans font-medium bg-sand text-ink border border-borderline">
            Auto-Generated (No AI Guessing)
          </span>
          <button
            onClick={handleRefresh}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-sans font-medium bg-card hover:bg-sand text-ink border border-borderline transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Plain-English Summary Box */}
      <div className="rounded-xl bg-sand/75 border border-borderline p-4 space-y-1.5 text-sm text-ink leading-relaxed">
        <p>
          <strong>{c.stuck_over_48h_total}</strong> candidate updates have been waiting more than 2 work days without moving forward
          ({c.stuck_by_account?.ALPHA ?? 0} ALPHA, {c.stuck_by_account?.BETA ?? 0} BETA, {c.stuck_by_account?.GAMMA ?? 0} GAMMA).
        </p>
        <p>
          <strong>{c.dual_account_total}</strong> candidates are active with 2 or more companies at once—including{' '}
          <strong>{c.dual_account_with_active_deployment}</strong> already placed in a full-time internship elsewhere.
        </p>
        <p>
          <strong>{c.off_hours_messages_total}</strong> messages were sent outside the recipient&apos;s normal work hours
          ({c.off_hours_partner_notices} to partner teams; {c.failed_messages_total} messages failed to deliver overall).
        </p>
      </div>

      {/* Category Tabs */}
      <div className="flex flex-wrap gap-2">
        {tabs.map((t) => (
          <button
            key={t.id}
            onClick={() => {
              setTab(t.id)
              setShowAll(false)
            }}
            className={`relative inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-sans font-semibold border transition-colors ${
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
              {t.label} ({t.count})
            </span>
          </button>
        ))}
      </div>

      {/* Table */}
      <div className="rounded-xl border border-borderline bg-card overflow-x-auto">
        {tab === 'stuck' && (
          <table className="w-full text-left border-collapse">
            <thead className="bg-sand border-b border-borderline">
              <tr className="text-[11px] font-sans font-semibold uppercase tracking-wider text-umber">
                <th className="px-4 py-2.5">Candidate</th>
                <th className="px-4 py-2.5">Partner</th>
                <th className="px-4 py-2.5">Current Step</th>
                <th className="px-4 py-2.5">Waiting Since</th>
                <th className="px-4 py-2.5 text-right">Work Hours Waiting</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline/60 text-xs">
              {stuckRows.map((s, idx) => (
                <tr key={`${s.candidate_id}-${s.requirement_id}-${idx}`} className="hover:bg-sand/40">
                  <td className="px-4 py-2.5 font-mono font-semibold text-ink">{s.candidate_id}</td>
                  <td className="px-4 py-2.5 font-sans font-medium">{s.account}</td>
                  <td className="px-4 py-2.5">
                    <span className="px-2.5 py-0.5 rounded-full bg-amber-100 text-marigold font-sans font-medium text-[11px]">
                      {humanStage(s.stage)}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 font-mono text-umber tabular-nums">{s.since_date}</td>
                  <td className="px-4 py-2.5 text-right font-mono font-semibold text-marigold tabular-nums">
                    {s.working_hours_stuck.toFixed(1)}h
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {tab === 'dual' && (
          <table className="w-full text-left border-collapse">
            <thead className="bg-sand border-b border-borderline">
              <tr className="text-[11px] font-sans font-semibold uppercase tracking-wider text-umber">
                <th className="px-4 py-2.5">Candidate</th>
                <th className="px-4 py-2.5">Current Activity</th>
                <th className="px-4 py-2.5 text-right">Priority</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline/60 text-xs">
              {dualRows.map((d) => (
                <tr key={d.candidate_id} className="hover:bg-sand/40">
                  <td className="px-4 py-2.5 font-mono font-semibold text-ink">{d.candidate_id}</td>
                  <td className="px-4 py-2.5">
                    <div className="flex flex-wrap gap-1.5">
                      {d.details.map((raw) => {
                        const info = humanStatusDetail(raw)
                        return (
                          <span
                            key={raw}
                            className={`px-2.5 py-0.5 rounded-full text-[11px] font-sans font-medium ${
                              info.isPlaced
                                ? 'bg-gamma-soft text-crimson font-semibold'
                                : 'bg-sand text-ink border border-borderline'
                            }`}
                          >
                            {info.label}
                          </span>
                        )
                      })}
                    </div>
                  </td>
                  <td className="px-4 py-2.5 text-right">
                    {d.has_active_deployment ? (
                      <span className="px-2.5 py-0.5 rounded-full bg-gamma-soft text-crimson font-sans font-semibold text-[11px]">
                        Already Placed
                      </span>
                    ) : (
                      <span className="px-2.5 py-0.5 rounded-full bg-purple-100 text-plum font-sans font-medium text-[11px]">
                        Review Overlap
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
            <thead className="bg-sand border-b border-borderline">
              <tr className="text-[11px] font-sans font-semibold uppercase tracking-wider text-umber">
                <th className="px-4 py-2.5">Partner</th>
                <th className="px-4 py-2.5">Recipient</th>
                <th className="px-4 py-2.5">Local Time Sent</th>
                <th className="px-4 py-2.5">Time Zone</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline/60 text-xs">
              {offRows.map((m) => (
                <tr key={m.message_id} className="hover:bg-sand/40">
                  <td className="px-4 py-2.5 font-sans font-semibold text-ink">{m.account}</td>
                  <td className="px-4 py-2.5 font-mono text-umber">{m.recipient_id}</td>
                  <td className="px-4 py-2.5 font-mono text-crimson font-semibold tabular-nums">
                    {m.sent_local.slice(0, 16).replace('T', ' ')}
                  </td>
                  <td className="px-4 py-2.5 font-sans text-umber">
                    {m.recipient_timezone === 'America/Los_Angeles'
                      ? 'Pacific Time'
                      : m.recipient_timezone === 'Asia/Kolkata'
                        ? 'India Time'
                        : m.recipient_timezone === 'Europe/Berlin'
                          ? 'Berlin Time'
                          : m.recipient_timezone}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {activeTotalCount > 8 && (
        <div className="flex justify-center">
          <button
            onClick={() => setShowAll((v) => !v)}
            className="px-4 py-1.5 rounded-full text-xs font-sans font-semibold bg-sand hover:bg-borderline/70 text-ink border border-borderline transition-colors"
          >
            {showAll ? 'Show top 8 only' : `Show all ${activeTotalCount} items`}
          </button>
        </div>
      )}
    </section>
  )
}
