import React, { useCallback, useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { Activity, Database, FileCheck2, RefreshCw, ShieldAlert } from 'lucide-react'
import { AccountKey, DashboardPayload } from './types'
import { SlaChartCard } from './components/SlaChartCard'
import { HandCheckDrawer } from './components/HandCheckDrawer'
import { DiagnosticsPanel } from './components/DiagnosticsPanel'
import { DigestPanel } from './components/DigestPanel'
import { DeadLetterTester } from './components/DeadLetterTester'

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ?? ''

const ACCOUNT_STYLES: Record<
  AccountKey,
  {
    name: string
    region: string
    promise: string
    metricUnit: string
    color: string
    soft: string
    targetLabel: string
  }
> = {
  ALPHA: {
    name: 'ALPHA',
    region: 'US Software · Pacific Time',
    promise: 'Promise: 3 interview-ready candidates within 5 business days',
    metricUnit: 'on time',
    color: '#2451D1',
    soft: '#E8EEFF',
    targetLabel: 'Goal: 90%+',
  },
  BETA: {
    name: 'BETA',
    region: 'EU Fintech · Berlin Time',
    promise: 'Promise: At least 90% of interns stay active through Day 90',
    metricUnit: 'retained',
    color: '#0F766E',
    soft: '#E3F5F1',
    targetLabel: 'Goal: 90%+',
  },
  GAMMA: {
    name: 'GAMMA',
    region: 'India Healthtech · India Time',
    promise: 'Promise: Keep interview no-shows under 10%',
    metricUnit: 'no-shows',
    color: '#D94B2B',
    soft: '#FDECE7',
    targetLabel: 'Goal: Under 10%',
  },
}

const containerVariants = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.06 } },
}

const itemVariants = {
  hidden: { opacity: 0, y: 14 },
  show: { opacity: 1, y: 0, transition: { type: 'spring', stiffness: 280, damping: 26 } },
}

function AnimatedNumber({ value, suffix = '%' }: { value: number; suffix?: string }) {
  const [display, setDisplay] = useState(0)
  useEffect(() => {
    const start = performance.now()
    const duration = 650
    let raf = 0
    const tick = (now: number) => {
      const p = Math.min((now - start) / duration, 1)
      const eased = 1 - Math.pow(1 - p, 3)
      setDisplay(value * eased)
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [value])

  return (
    <span className="tabular-nums">
      {display.toFixed(1)}
      {suffix}
    </span>
  )
}

export default function App() {
  const [data, setData] = useState<DashboardPayload | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [selectedAccount, setSelectedAccount] = useState<AccountKey>('ALPHA')
  const [drawerOpen, setDrawerOpen] = useState(false)

  const fetchDashboard = useCallback(async () => {
    try {
      setError(null)
      const resp = await fetch(`${API_BASE}/api/dashboard`)
      if (!resp.ok) throw new Error(`API returned ${resp.status}`)
      setData(await resp.json())
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchDashboard()
  }, [fetchDashboard])

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-parchment">
        <div className="editorial-card rounded-2xl px-8 py-6 flex items-center gap-3">
          <RefreshCw className="w-5 h-5 animate-spin text-alpha" />
          <span className="font-sans text-sm text-umber">Loading live partner performance…</span>
        </div>
      </div>
    )
  }

  if (error || !data) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-parchment p-6">
        <div className="editorial-card rounded-2xl p-8 max-w-md text-center space-y-3">
          <ShieldAlert className="w-8 h-8 text-crimson mx-auto" />
          <h1 className="font-display text-2xl font-semibold text-ink">Couldn’t Load Dashboard</h1>
          <p className="text-sm text-umber">{error ?? 'No data received from the server.'}</p>
          <button
            onClick={fetchDashboard}
            className="px-4 py-2 rounded-xl bg-ink text-parchment font-sans text-xs font-semibold"
          >
            Try Again
          </button>
        </div>
      </div>
    )
  }

  const alphaEligible = data.sla.ALPHA.reduce((a, w) => a + w.eligible_requirements, 0)
  const alphaPending = data.sla.ALPHA.reduce((a, w) => a + w.pending_requirements, 0)
  const alphaMet = data.sla.ALPHA.reduce((a, w) => a + w.met_requirements, 0)
  const alphaPct = alphaEligible ? (100 * alphaMet) / alphaEligible : 0

  const betaCohort = data.sla.BETA.reduce((a, w) => a + w.day90_cohort_size, 0)
  const betaRetained = data.sla.BETA.reduce((a, w) => a + w.retained_deployments, 0)
  const betaChurned = data.sla.BETA.reduce((a, w) => a + w.churned_deployments, 0)
  const betaPct = betaCohort ? (100 * betaRetained) / betaCohort : 0

  const gammaTotal = data.sla.GAMMA.reduce((a, w) => a + w.total_interviews, 0)
  const gammaNoShow = data.sla.GAMMA.reduce((a, w) => a + w.no_show_interviews, 0)
  const gammaPct = gammaTotal ? (100 * gammaNoShow) / gammaTotal : 0
  const gammaFailedReminders = data.diagnostics.before_after.GAMMA.v3_failed

  const cards: Array<{ key: AccountKey; pct: number; ratio: string; meeting: boolean }> = [
    {
      key: 'ALPHA',
      pct: alphaPct,
      ratio: `${alphaMet} of ${alphaEligible} roles filled on time (${alphaPending} still open)`,
      meeting: alphaPct >= 90,
    },
    {
      key: 'BETA',
      pct: betaPct,
      ratio: `${betaRetained} of ${betaCohort} interns still active at Day 90 (${betaChurned} left early)`,
      meeting: betaPct >= 90,
    },
    {
      key: 'GAMMA',
      pct: gammaPct,
      ratio: `${gammaNoShow} of ${gammaTotal} interviews missed (${gammaFailedReminders} reminders failed)`,
      meeting: gammaPct < 10,
    },
  ]

  const hc = data.hand_checks[selectedAccount]

  return (
    <div className="min-h-screen pb-20">
      {/* Masthead */}
      <header className="border-b border-borderline bg-card/85 backdrop-blur-md sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-5 sm:px-8 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className="w-10 h-10 rounded-xl bg-ink text-parchment flex items-center justify-center font-display text-xl font-bold shadow-sm">
              A
            </div>
            <div>
              <h1 className="font-display text-xl sm:text-2xl font-semibold text-ink leading-none">
                AntBox Deployment Desk
              </h1>
              <p className="text-xs font-sans text-umber mt-1">
                Partner Performance &amp; Daily Operations · Oct 5 – Nov 29, 2026
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs font-sans font-medium">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-beta-soft text-beta border border-beta/25">
              <Activity className="w-3.5 h-3.5" />
              Database Connected
            </span>
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-sand text-ink border border-borderline tabular-nums">
              <Database className="w-3.5 h-3.5 text-umber" />
              {data.health.raw_events.toLocaleString()} Valid Updates
            </span>
            <span className="px-3 py-1 rounded-full bg-gamma-soft text-crimson border border-crimson/20 tabular-nums">
              {data.health.dead_letter_events} Blocked Errors
            </span>
          </div>
        </div>
      </header>

      <motion.main
        variants={containerVariants}
        initial="hidden"
        animate="show"
        className="max-w-7xl mx-auto px-5 sm:px-8 pt-9 space-y-10"
      >
        {/* Hero Intro */}
        <motion.section variants={itemVariants} className="flex flex-wrap items-end justify-between gap-6">
          <div className="max-w-2xl">
            <h2 className="font-display text-4xl sm:text-5xl font-semibold text-ink tracking-tight leading-[1.08]">
              Are we keeping our promises to partners?
            </h2>
            <p className="text-sm sm:text-base text-umber mt-3 leading-relaxed">
              Live tracker for ALPHA, BETA, and GAMMA—showing what slipped, why it happened, what we fixed, and who needs action today.
            </p>
          </div>

          <button
            onClick={() => setDrawerOpen(true)}
            className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-ink hover:bg-ink/90 text-parchment font-sans text-xs font-semibold shadow-md transition-transform hover:-translate-y-0.5"
          >
            <FileCheck2 className="w-4 h-4" />
            See Week-by-Week Proof ({hc.rows.length} rows)
          </button>
        </motion.section>

        {/* Top 3 Partner Cards */}
        <motion.section variants={itemVariants} className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {cards.map((c) => {
            const st = ACCOUNT_STYLES[c.key]
            const active = selectedAccount === c.key
            return (
              <button
                key={c.key}
                onClick={() => setSelectedAccount(c.key)}
                className="editorial-card rounded-2xl p-6 text-left relative overflow-hidden"
                style={{
                  borderColor: active ? st.color : undefined,
                  boxShadow: active ? `0 8px 30px -12px ${st.color}44` : undefined,
                }}
              >
                <div className="absolute top-0 left-0 right-0 h-1" style={{ backgroundColor: st.color }} />
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span
                      className="inline-block px-2.5 py-0.5 rounded-full text-xs font-sans font-bold"
                      style={{ backgroundColor: st.soft, color: st.color }}
                    >
                      {st.name}
                    </span>
                    <p className="text-xs font-sans text-umber mt-1.5">{st.region}</p>
                  </div>
                  <span
                    className={`px-2.5 py-0.5 rounded-full text-[11px] font-sans font-semibold border ${
                      c.meeting
                        ? 'bg-beta-soft text-beta border-beta/25'
                        : 'bg-gamma-soft text-crimson border-crimson/20'
                    }`}
                  >
                    {c.meeting ? 'Meeting Target' : 'Missing Target'}
                  </span>
                </div>

                <div className="mt-5 flex items-baseline justify-between gap-2">
                  <div>
                    <p className="font-display text-5xl font-semibold tabular-nums" style={{ color: st.color }}>
                      <AnimatedNumber value={c.pct} />
                    </p>
                    <p className="text-xs font-sans font-semibold text-umber mt-1">{st.metricUnit}</p>
                  </div>
                  <span className="text-xs font-sans font-medium text-umber bg-sand px-2.5 py-1 rounded-lg border border-borderline">
                    {st.targetLabel}
                  </span>
                </div>

                <div className="mt-3 pt-3 border-t border-borderline text-xs font-sans font-medium text-ink">
                  {c.ratio}
                </div>
                <p className="text-xs text-umber mt-1.5 leading-snug">{st.promise}</p>
              </button>
            )
          })}
        </motion.section>

        {/* Account Switcher Pill Tabs + Chart */}
        <motion.section
          initial={{ opacity: 0, y: 16 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.15 }}
          transition={{ duration: 0.45 }}
          className="space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="inline-flex p-1 rounded-xl bg-sand border border-borderline">
              {(['ALPHA', 'BETA', 'GAMMA'] as AccountKey[]).map((key) => {
                const st = ACCOUNT_STYLES[key]
                return (
                  <button
                    key={key}
                    onClick={() => setSelectedAccount(key)}
                    className={`relative px-5 py-2 rounded-lg text-xs font-sans font-semibold transition-colors ${
                      selectedAccount === key ? 'text-white' : 'text-umber hover:text-ink'
                    }`}
                  >
                    {selectedAccount === key && (
                      <motion.span
                        layoutId="account-switcher-pill"
                        transition={{ type: 'spring', stiffness: 420, damping: 30 }}
                        className="absolute inset-0 rounded-lg shadow-sm"
                        style={{ backgroundColor: st.color }}
                      />
                    )}
                    <span className="relative z-10">{key}</span>
                  </button>
                )
              })}
            </div>

            <button
              onClick={() => setDrawerOpen(true)}
              className="text-xs font-sans font-semibold text-ink hover:underline inline-flex items-center gap-1.5"
            >
              <FileCheck2 className="w-3.5 h-3.5" />
              See Week-by-Week Proof ({hc.rows.length} rows) →
            </button>
          </div>

          <SlaChartCard
            account={selectedAccount}
            alphaData={data.sla.ALPHA}
            betaData={data.sla.BETA}
            gammaData={data.sla.GAMMA}
            swings={data.diagnostics.swings}
          />
        </motion.section>

        {/* What Went Wrong & Fixes */}
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.1 }}
          transition={{ duration: 0.45 }}
        >
          <DiagnosticsPanel diagnostics={data.diagnostics} />
        </motion.div>

        {/* Today's Action List */}
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.1 }}
          transition={{ duration: 0.45 }}
        >
          <DigestPanel
            digest={data.digest}
            apiBase={API_BASE}
            onRefresh={(next) => setData((prev) => (prev ? { ...prev, digest: next } : prev))}
          />
        </motion.div>

        {/* Error Safety Net */}
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.1 }}
          transition={{ duration: 0.45 }}
        >
          <DeadLetterTester
            apiBase={API_BASE}
            total={data.dead_letters.total}
            byCategory={data.dead_letters.by_category}
            items={data.dead_letters.items}
            onUpdated={fetchDashboard}
          />
        </motion.div>
      </motion.main>

      <HandCheckDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        account={selectedAccount}
        weekStart={hc.week_start}
        rows={hc.rows}
      />
    </div>
  )
}
