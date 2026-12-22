import React from 'react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { AccountKey, AlphaWeek, BetaWeek, GammaWeek, SwingItem } from '../types'

interface Props {
  account: AccountKey
  alphaData: AlphaWeek[]
  betaData: BetaWeek[]
  gammaData: GammaWeek[]
  swings: SwingItem[]
}

const META: Record<AccountKey, { color: string; soft: string; target: number; targetLabel: string }> = {
  ALPHA: { color: '#2451D1', soft: '#E8EEFF', target: 90, targetLabel: 'Goal: 90%+' },
  BETA: { color: '#0F766E', soft: '#E3F5F1', target: 90, targetLabel: 'Goal: 90%+' },
  GAMMA: { color: '#D94B2B', soft: '#FDECE7', target: 10, targetLabel: 'Goal: Under 10%' },
}

function plainSwingReason(account: AccountKey, weekStart: string, delta: number): string {
  if (account === 'ALPHA') {
    if (weekStart === '2026-10-26')
      return 'Partner timezone was accidentally changed to India time, booking interviews in the middle of the US night.'
    if (weekStart === '2026-11-02')
      return 'Wrong timezone continued all week, and already-placed interns started slipping into new bookings.'
    if (weekStart === '2026-11-09')
      return 'Small batch of 6 roles temporarily rebounded before both underlying issues were fixed.'
    return 'Wrong timezone and already-placed intern conflicts caused 5 of 6 roles to miss the target.'
  }
  if (account === 'BETA') {
    if (weekStart === '2026-10-12')
      return 'One intern left early before Day 90, bringing the week just below the 90% goal.'
    if (weekStart === '2026-10-19')
      return 'Four interns hired under the lowered test score left before reaching Day 90.'
    if (weekStart === '2026-10-26')
      return 'A stronger batch of interns stayed active, with only one early exit.'
    if (weekStart === '2026-11-09')
      return 'All 3 interns reaching Day 90 this week remained active.'
    if (weekStart === '2026-11-16')
      return 'One intern hired with a low test score exited before Day 90.'
    return delta > 0
      ? 'All 5 interns reaching Day 90 this week remained active.'
      : 'An early exit lowered this week’s retention percentage.'
  }
  // GAMMA
  if (weekStart === '2026-10-12')
    return 'Two missed interviews out of 13 pushed the rate up slightly.'
  if (weekStart === '2026-10-19')
    return 'Rate dipped before the WhatsApp reminder outage took full effect on Oct 20.'
  if (weekStart === '2026-10-26')
    return 'First full week where all WhatsApp interview reminders stopped sending.'
  if (weekStart === '2026-11-09')
    return 'Ongoing reminder outage left candidates without interview alerts.'
  if (weekStart === '2026-11-16')
    return 'Lighter interview week dipped the rate, though reminders were still blocked.'
  return 'Peak missed-interview week caused by the ongoing WhatsApp reminder outage.'
}

interface ChartPoint {
  week: string
  week_start: string
  value: number | null
  ratio: string
  delta: number | null
  isSwing: boolean
  swingReason?: string
}

export const SlaChartCard: React.FC<Props> = ({ account, alphaData, betaData, gammaData, swings }) => {
  const meta = META[account]
  const swingMap = new Map(swings.filter((s) => s.account === account).map((s) => [s.week_start, s]))

  const data: ChartPoint[] =
    account === 'ALPHA'
      ? alphaData.map((w) => ({
          week: `Week ${w.week_num}`,
          week_start: w.week_start,
          value: w.sla_pct,
          ratio:
            w.eligible_requirements > 0
              ? `${w.met_requirements} of ${w.eligible_requirements}`
              : `${w.pending_requirements} open`,
          delta: w.wow_delta_pts,
          isSwing: swingMap.has(w.week_start),
          swingReason: swingMap.has(w.week_start)
            ? plainSwingReason(account, w.week_start, w.wow_delta_pts ?? 0)
            : undefined,
        }))
      : account === 'BETA'
        ? betaData.map((w) => ({
            week: `Week ${w.week_num}`,
            week_start: w.week_start,
            value: w.retention_pct,
            ratio: `${w.retained_deployments} of ${w.day90_cohort_size}`,
            delta: w.wow_delta_pts,
            isSwing: swingMap.has(w.week_start),
            swingReason: swingMap.has(w.week_start)
              ? plainSwingReason(account, w.week_start, w.wow_delta_pts ?? 0)
              : undefined,
          }))
        : gammaData.map((w) => ({
            week: `Week ${w.week_num}`,
            week_start: w.week_start,
            value: w.no_show_pct,
            ratio: `${w.no_show_interviews} of ${w.total_interviews}`,
            delta: w.wow_delta_pts,
            isSwing: swingMap.has(w.week_start),
            swingReason: swingMap.has(w.week_start)
              ? plainSwingReason(account, w.week_start, w.wow_delta_pts ?? 0)
              : undefined,
          }))

  const gradientId = `grad-${account}`
  const maxY = account === 'GAMMA' ? 45 : 108

  return (
    <div className="editorial-card rounded-2xl p-6">
      <div className="flex flex-wrap items-start justify-between gap-3 mb-5">
        <div>
          <p className="text-xs font-sans font-semibold text-umber">{account}</p>
          <h3 className="font-display text-2xl font-semibold text-ink mt-0.5">
            8-Week Performance Trend
          </h3>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs font-sans font-medium">
          <span
            className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full border"
            style={{ backgroundColor: meta.soft, color: meta.color, borderColor: `${meta.color}33` }}
          >
            <span className="w-2 h-2 rounded-full" style={{ backgroundColor: meta.color }} />
            Weekly Result
          </span>
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-sand text-ink border border-borderline">
            <span className="w-4 border-t-2 border-dashed border-ink/60" />
            Contract Goal ({meta.targetLabel})
          </span>
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-sand text-umber border border-borderline">
            <span className="relative flex h-2 w-2">
              <span className="pulse-ring absolute inline-flex h-full w-full rounded-full bg-crimson opacity-75" />
              <span className="relative inline-flex rounded-full h-2 w-2 bg-crimson" />
            </span>
            Big Weekly Drop/Jump (&gt;5%)
          </span>
        </div>
      </div>

      <div className="h-[290px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 14, right: 16, left: -12, bottom: 4 }}>
            <defs>
              <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={meta.color} stopOpacity={0.28} />
                <stop offset="95%" stopColor={meta.color} stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 4" stroke="#E2D9C8" vertical={false} />
            <XAxis
              dataKey="week"
              tick={{ fill: '#5C554C', fontSize: 12, fontFamily: 'Plus Jakarta Sans' }}
              axisLine={{ stroke: '#E2D9C8' }}
              tickLine={false}
            />
            <YAxis
              domain={[0, maxY]}
              tickFormatter={(v) => `${v}%`}
              tick={{ fill: '#5C554C', fontSize: 12, fontFamily: 'JetBrains Mono' }}
              axisLine={false}
              tickLine={false}
            />
            <ReferenceLine
              y={meta.target}
              stroke={account === 'GAMMA' ? '#C81E4B' : '#1B1917'}
              strokeDasharray="6 4"
              strokeWidth={1.5}
              strokeOpacity={0.55}
            />
            <Tooltip
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null
                const pt = payload[0].payload as ChartPoint
                return (
                  <div className="bg-card border border-borderline rounded-xl shadow-lg p-3.5 max-w-xs">
                    <div className="flex items-center justify-between gap-4 mb-1">
                      <span className="font-sans text-xs font-semibold text-umber">
                        {pt.week} ({pt.week_start})
                      </span>
                      <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded bg-sand text-ink">
                        {pt.ratio}
                      </span>
                    </div>
                    <p className="font-display text-2xl font-semibold tabular-nums" style={{ color: meta.color }}>
                      {pt.value !== null ? `${pt.value.toFixed(1)}%` : 'Still open'}
                    </p>
                    {pt.delta !== null && (
                      <p
                        className={`text-xs font-sans font-medium mt-1 ${
                          Math.abs(pt.delta) > 5 ? 'text-crimson' : 'text-umber'
                        }`}
                      >
                        Change vs prior week: {pt.delta > 0 ? `+${pt.delta.toFixed(1)}` : pt.delta.toFixed(1)} pts
                      </p>
                    )}
                    {pt.swingReason && (
                      <p className="text-xs text-ink/90 mt-2 pt-2 border-t border-borderline leading-relaxed">
                        {pt.swingReason}
                      </p>
                    )}
                  </div>
                )
              }}
            />
            <Area
              type="monotone"
              dataKey="value"
              stroke={meta.color}
              strokeWidth={2.75}
              fillOpacity={1}
              fill={`url(#${gradientId})`}
              connectNulls={false}
              dot={(dotProps) => {
                const { cx, cy, payload } = dotProps
                if (cx == null || cy == null || payload.value === null) return <g key={`empty-${payload.week}`} />
                if (payload.isSwing) {
                  return (
                    <g key={`dot-${payload.week}`}>
                      <circle cx={cx} cy={cy} r={10} fill="#C81E4B" opacity={0.18} />
                      <circle cx={cx} cy={cy} r={5.5} fill="#C81E4B" stroke="#FCF9F3" strokeWidth={2} />
                    </g>
                  )
                }
                return (
                  <circle
                    key={`dot-${payload.week}`}
                    cx={cx}
                    cy={cy}
                    r={4.2}
                    fill={meta.color}
                    stroke="#FCF9F3"
                    strokeWidth={2}
                  />
                )
              }}
              activeDot={{ r: 7, fill: meta.color, stroke: '#FCF9F3', strokeWidth: 2 }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* Why the Numbers Moved (>5% Weekly Changes) */}
      <div className="mt-5 pt-4 border-t border-borderline">
        <p className="text-xs font-sans font-semibold text-ink mb-2.5">
          Why the Numbers Moved (&gt;5% Weekly Changes)
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
          {swings
            .filter((s) => s.account === account)
            .map((s) => (
              <div
                key={`${s.account}-${s.week_start}`}
                className="flex items-start gap-2.5 rounded-xl bg-sand/70 border border-borderline px-3.5 py-2.5"
              >
                <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded-md bg-card border border-borderline text-crimson shrink-0 tabular-nums">
                  {s.wow_delta_pts > 0 ? `+${s.wow_delta_pts.toFixed(1)}` : s.wow_delta_pts.toFixed(1)}
                </span>
                <div className="min-w-0">
                  <p className="text-xs font-sans font-semibold text-ink">
                    Week {s.week_num} ({s.week_start}) · {s.num} of {s.den} ({s.metric_pct.toFixed(1)}%)
                  </p>
                  <p className="text-xs text-umber mt-0.5 leading-snug">
                    {plainSwingReason(s.account, s.week_start, s.wow_delta_pts)}
                  </p>
                </div>
              </div>
            ))}
        </div>
      </div>
    </div>
  )
}
