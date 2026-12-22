import React from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { CheckCircle2, X, XCircle } from 'lucide-react'
import { AccountKey } from '../types'

interface Props {
  open: boolean
  onClose: () => void
  account: AccountKey
  weekStart: string
  rows: Array<Record<string, unknown>>
}

const ACCENT: Record<AccountKey, string> = {
  ALPHA: '#2451D1',
  BETA: '#0F766E',
  GAMMA: '#D94B2B',
}

export const HandCheckDrawer: React.FC<Props> = ({ open, onClose, account, weekStart, rows }) => {
  const columns = rows.length ? Object.keys(rows[0]) : []

  const formatCell = (col: string, val: unknown) => {
    if (val === null || val === undefined) return <span className="text-umber/60">—</span>
    if (typeof val === 'boolean') {
      const positive =
        col === 'is_met' || col === 'is_retained' || col === 'attended'
          ? val
          : col === 'is_no_show' || col === 'is_pending'
            ? !val
            : val
      return (
        <span
          className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-mono font-medium ${
            positive
              ? 'bg-beta-soft text-beta'
              : 'bg-gamma-soft text-crimson'
          }`}
        >
          {positive ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
          {String(val)}
        </span>
      )
    }
    const s = String(val)
    if (s.includes('T') && s.length > 18) return s.slice(0, 16).replace('T', ' ')
    return s
  }

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 z-40 bg-ink/35 backdrop-blur-[2px]"
          />
          <motion.aside
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ type: 'spring', stiffness: 320, damping: 32 }}
            className="fixed right-0 top-0 bottom-0 z-50 w-full max-w-3xl bg-parchment border-l border-borderline shadow-2xl flex flex-col"
          >
            <div className="px-6 py-5 border-b border-borderline bg-card flex items-center justify-between gap-4">
              <div>
                <p className="text-xs font-mono uppercase tracking-wider text-umber">
                  Hand-Check Proof · SQL Row-Level Audit
                </p>
                <h3 className="font-display text-2xl font-semibold text-ink mt-0.5">
                  <span style={{ color: ACCENT[account] }}>{account}</span> — Week of {weekStart}
                </h3>
                <p className="text-xs text-umber mt-1 font-mono">
                  Exact rows returned: <strong className="text-ink">{rows.length}</strong> (matches SQL SLA view denominator)
                </p>
              </div>
              <button
                onClick={onClose}
                className="p-2 rounded-xl border border-borderline bg-parchment hover:bg-sand text-ink transition-colors"
                aria-label="Close drawer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="flex-1 overflow-auto p-6">
              <div className="rounded-xl border border-borderline bg-card overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-sand/80 border-b border-borderline">
                      {columns.map((c) => (
                        <th key={c} className="px-3.5 py-2.5 text-[11px] font-mono uppercase tracking-wider text-umber whitespace-nowrap">
                          {c.replace(/_/g, ' ')}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-borderline/70">
                    {rows.map((r, i) => (
                      <tr key={i} className="hover:bg-sand/40 transition-colors">
                        {columns.map((c) => (
                          <td key={c} className="px-3.5 py-2.5 text-xs font-mono text-ink whitespace-nowrap tabular-nums">
                            {formatCell(c, r[c])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  )
}
