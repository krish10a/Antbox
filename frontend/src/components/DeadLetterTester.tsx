import React, { useState } from 'react'
import { AlertTriangle, Send, ShieldAlert } from 'lucide-react'
import { DeadLetterItem } from '../types'

interface Props {
  apiBase: string
  total: number
  byCategory: Array<{ category: string; cnt: number }>
  items: DeadLetterItem[]
  onUpdated: () => Promise<void>
}

function humanErrorReason(raw: string): string {
  const lower = raw.toLowerCase()
  if (lower.startsWith('missing_candidate_id')) return 'Missing candidate ID'
  if (lower.startsWith('invalid_timestamp')) return 'Invalid date'
  if (lower.startsWith('invalid_account')) return 'Unknown partner name'
  if (lower.startsWith('invalid_json')) return 'Broken JSON format'
  if (lower.startsWith('unknown_event_type')) return 'Unknown update type'
  if (lower.startsWith('missing_event_id')) return 'Missing update ID'
  return raw
}

function humanCategory(cat: string): string {
  const map: Record<string, string> = {
    missing_candidate_id: 'Missing candidate ID',
    invalid_timestamp: 'Invalid date',
    invalid_account: 'Unknown partner name',
    invalid_json: 'Broken JSON format',
  }
  return map[cat] ?? cat.replace(/_/g, ' ')
}

const PRESETS: Record<string, string> = {
  'Missing candidate ID': JSON.stringify(
    {
      event_id: `evt_demo_null_${Date.now().toString().slice(-4)}`,
      type: 'interview_scheduled',
      candidate_id: null,
      account: 'ALPHA',
      requirement_id: 'R-ALPHA-001',
      ts: '2026-11-27T10:00:00-08:00',
      payload: {},
    },
    null,
    2,
  ),
  'Unknown partner name': JSON.stringify(
    {
      event_id: 'evt_demo_acct_01',
      type: 'shortlisted',
      candidate_id: 'C00999',
      account: 'DELTA',
      requirement_id: 'R-DELTA-001',
      ts: '2026-11-27T10:00:00+05:30',
      payload: {},
    },
    null,
    2,
  ),
  'Invalid date': JSON.stringify(
    {
      schema_version: 2,
      id: 'evt_demo_ts_01',
      event_type: 'sprint.submitted',
      occurred_at: 'yesterday',
      data: { candidate: { id: 'C00888' }, account_code: null, req_id: null, score: 75 },
    },
    null,
    2,
  ),
  'Broken JSON format': '{"event_id": "evt_demo_trunc", "type": "sprint_subm',
}

export const DeadLetterTester: React.FC<Props> = ({ apiBase, total, byCategory, items, onUpdated }) => {
  const [payload, setPayload] = useState<string>(PRESETS['Missing candidate ID'])
  const [sending, setSending] = useState(false)
  const [lastResult, setLastResult] = useState<{ status: number; body: string } | null>(null)

  const handleSend = async () => {
    setSending(true)
    try {
      const resp = await fetch(`${apiBase}/webhooks/events`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Source-File': 'live_ui_tester' },
        body: payload,
      })
      const text = await resp.text()
      setLastResult({ status: resp.status, body: text })
      await onUpdated()
    } catch (err) {
      setLastResult({ status: 0, body: String(err) })
    } finally {
      setSending(false)
    }
  }

  return (
    <section className="editorial-card rounded-2xl p-6 space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="font-display text-3xl font-semibold text-ink">
            Error Safety Net — Test a Broken Update Live
          </h2>
          <p className="text-sm text-umber mt-1">
            Bad data never crashes the system. It gets caught, explained, and saved here for review.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-sans font-semibold bg-gamma-soft text-crimson border border-crimson/20 tabular-nums">
            <ShieldAlert className="w-3.5 h-3.5" />
            {total} Blocked
          </span>
          {byCategory.map((c) => (
            <span
              key={c.category}
              className="px-2.5 py-1 rounded-full text-xs font-sans bg-sand text-umber border border-borderline tabular-nums"
            >
              {humanCategory(c.category)}: <strong className="text-ink">{c.cnt}</strong>
            </span>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-5">
        {/* Live Test Panel */}
        <div className="lg:col-span-2 flex flex-col gap-3">
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(PRESETS).map(([label, raw]) => (
              <button
                key={label}
                onClick={() => setPayload(raw)}
                className="px-2.5 py-1 rounded-lg text-[11px] font-sans font-medium bg-sand hover:bg-borderline/70 text-ink border border-borderline transition-colors"
              >
                {label}
              </button>
            ))}
          </div>
          <textarea
            value={payload}
            onChange={(e) => setPayload(e.target.value)}
            rows={7}
            className="w-full rounded-xl border border-borderline bg-ink text-[#F5EFE6] font-mono text-xs p-3.5 focus:outline-none focus:ring-2 focus:ring-crimson/40"
          />
          <button
            onClick={handleSend}
            disabled={sending}
            className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-crimson hover:bg-crimson/90 text-white font-sans text-xs font-semibold shadow-sm transition-all disabled:opacity-50"
          >
            <Send className="w-3.5 h-3.5" />
            {sending ? 'Sending test update…' : 'Send Broken Test Update'}
          </button>

          {lastResult && (
            <div className="rounded-xl border border-borderline bg-sand/80 p-3 text-xs font-sans">
              <div className="flex items-center justify-between mb-1">
                <span className="font-semibold text-ink">
                  {lastResult.status === 422 ? 'Safely Blocked & Saved' : 'Server Response'}
                </span>
                <span
                  className={`px-2 py-0.5 rounded font-mono font-semibold ${
                    lastResult.status === 422
                      ? 'bg-gamma-soft text-crimson'
                      : 'bg-beta-soft text-beta'
                  }`}
                >
                  HTTP {lastResult.status}
                </span>
              </div>
              <pre className="whitespace-pre-wrap break-all font-mono text-[11px] text-ink/85">
                {lastResult.body}
              </pre>
            </div>
          )}
        </div>

        {/* Top 6 Recent Blocked Errors */}
        <div className="lg:col-span-3 rounded-xl border border-borderline bg-card overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead className="bg-sand border-b border-borderline">
              <tr className="text-[11px] font-sans font-semibold uppercase tracking-wider text-umber">
                <th className="px-4 py-2.5">#</th>
                <th className="px-4 py-2.5">What Was Wrong</th>
                <th className="px-4 py-2.5">Source</th>
                <th className="px-4 py-2.5">Snippet</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline/60 text-xs">
              {items.slice(0, 6).map((dl) => (
                <tr key={dl.id} className="hover:bg-sand/40">
                  <td className="px-4 py-3 font-mono font-semibold text-ink tabular-nums">#{dl.id}</td>
                  <td className="px-4 py-3">
                    <span className="inline-flex items-center gap-1.5 text-crimson font-sans font-semibold">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                      {humanErrorReason(dl.error_reason)}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-sans text-umber whitespace-nowrap">
                    {dl.source_file === 'live_ui_tester'
                      ? 'Live test'
                      : dl.source_file === 'live_demo'
                        ? 'Live demo'
                        : dl.source_file ?? 'Upload'}
                  </td>
                  <td className="px-4 py-3 font-mono text-umber/90 max-w-[200px] truncate" title={dl.raw_preview}>
                    {dl.raw_preview}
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
