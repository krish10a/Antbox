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

const PRESETS: Record<string, string> = {
  'Null Candidate': JSON.stringify(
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
  'Bad Account': JSON.stringify(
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
  'Bad Timestamp': JSON.stringify(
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
  'Truncated JSON': '{"event_id": "evt_demo_trunc", "type": "sprint_subm',
}

export const DeadLetterTester: React.FC<Props> = ({ apiBase, total, byCategory, items, onUpdated }) => {
  const [payload, setPayload] = useState<string>(PRESETS['Null Candidate'])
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
          <p className="text-xs font-mono uppercase tracking-wider text-umber">
            Resilience Proof · Live Quarantine Tester
          </p>
          <h2 className="font-display text-3xl font-semibold text-ink mt-0.5">
            Dead-Letter Queue &amp; Webhook Sandbox
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-mono font-semibold bg-gamma-soft text-crimson border border-crimson/20 tabular-nums">
            <ShieldAlert className="w-3.5 h-3.5" />
            {total} Quarantined
          </span>
          {byCategory.map((c) => (
            <span
              key={c.category}
              className="px-2.5 py-1 rounded-full text-[11px] font-mono bg-sand text-umber border border-borderline tabular-nums"
            >
              {c.category}: <strong className="text-ink">{c.cnt}</strong>
            </span>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-5">
        {/* Interactive Webhook Fire Panel */}
        <div className="lg:col-span-2 flex flex-col gap-3">
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(PRESETS).map(([label, raw]) => (
              <button
                key={label}
                onClick={() => setPayload(raw)}
                className="px-2.5 py-1 rounded-lg text-[11px] font-mono bg-sand hover:bg-borderline/70 text-ink border border-borderline transition-colors"
              >
                {label}
              </button>
            ))}
          </div>
          <textarea
            value={payload}
            onChange={(e) => setPayload(e.target.value)}
            rows={8}
            className="w-full rounded-xl border border-borderline bg-ink text-[#F5EFE6] font-mono text-xs p-3.5 focus:outline-none focus:ring-2 focus:ring-crimson/40"
          />
          <button
            onClick={handleSend}
            disabled={sending}
            className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-crimson hover:bg-crimson/90 text-white font-mono text-xs font-semibold shadow-sm transition-all disabled:opacity-50"
          >
            <Send className="w-3.5 h-3.5" />
            {sending ? 'Sending to POST /webhooks/events…' : 'Fire Payload to POST /webhooks/events'}
          </button>

          {lastResult && (
            <div className="rounded-xl border border-borderline bg-sand/80 p-3 text-xs font-mono">
              <div className="flex items-center justify-between mb-1">
                <span className="text-umber">HTTP Response</span>
                <span
                  className={`px-2 py-0.5 rounded font-semibold ${
                    lastResult.status === 422
                      ? 'bg-gamma-soft text-crimson'
                      : 'bg-beta-soft text-beta'
                  }`}
                >
                  {lastResult.status}
                </span>
              </div>
              <pre className="whitespace-pre-wrap break-all text-[11px] text-ink/90">
                {lastResult.body}
              </pre>
            </div>
          )}
        </div>

        {/* Live Quarantined Rows */}
        <div className="lg:col-span-3 rounded-xl border border-borderline bg-card overflow-x-auto max-h-[340px] overflow-y-auto">
          <table className="w-full text-left border-collapse">
            <thead className="sticky top-0 bg-sand border-b border-borderline">
              <tr className="text-[11px] font-mono uppercase tracking-wider text-umber">
                <th className="px-3.5 py-2.5">ID</th>
                <th className="px-3.5 py-2.5">Error Reason</th>
                <th className="px-3.5 py-2.5">Source</th>
                <th className="px-3.5 py-2.5">Raw Preview</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline/60 font-mono text-xs">
              {items.slice(0, 15).map((dl) => (
                <tr key={dl.id} className="hover:bg-sand/40">
                  <td className="px-3.5 py-2.5 font-semibold text-ink tabular-nums">#{dl.id}</td>
                  <td className="px-3.5 py-2.5">
                    <span className="inline-flex items-center gap-1 text-crimson font-medium">
                      <AlertTriangle className="w-3 h-3 shrink-0" />
                      <span className="truncate max-w-[200px]" title={dl.error_reason}>
                        {dl.error_reason}
                      </span>
                    </span>
                  </td>
                  <td className="px-3.5 py-2.5 text-umber whitespace-nowrap">{dl.source_file ?? '—'}</td>
                  <td className="px-3.5 py-2.5 text-umber/90 max-w-[220px] truncate" title={dl.raw_preview}>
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
