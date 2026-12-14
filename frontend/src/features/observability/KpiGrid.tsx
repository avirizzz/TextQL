import type { MetricsSummary } from '@/lib/types'
import { Reveal } from './Page'
import { splitMs } from './format'
import { StatTile } from './StatTile'

/** Success rate may arrive as a 0-1 fraction or a percentage. */
const pct = (r: number) => (r <= 1 ? r * 100 : r)

export function KpiGrid({ m, loading }: { m: MetricsSummary | undefined; loading: boolean }) {
  const p50 = m ? splitMs(m.p50_ms) : null
  const p95 = m ? splitMs(m.p95_ms) : null
  const rate = m ? pct(m.success_rate) : null
  const perRun = m && m.runs ? m.cost_usd / m.runs : 0
  return (
    <Reveal i={1}>
      <div className="stat-grid">
        <StatTile label="Runs" value={m?.runs} loading={loading} hint="agent executions" />
        <StatTile label="Success rate" value={rate} decimals={1} suffix="%" loading={loading}
          tone={rate == null || !m?.runs ? undefined : rate >= 90 ? 'good' : rate < 60 ? 'bad' : undefined}
          hint={m ? `${m.by_status.error ?? 0} errors` : undefined} />
        <StatTile label="Latency p50" value={p50?.value} decimals={p50?.decimals} suffix={p50?.unit} loading={loading} hint="median" />
        <StatTile label="Latency p95" value={p95?.value} decimals={p95?.decimals} suffix={p95?.unit} loading={loading} hint="slowest 5%" />
        <StatTile label="Tokens in" value={m?.tokens_in} loading={loading} hint="prompt" />
        <StatTile label="Tokens out" value={m?.tokens_out} loading={loading} hint="completion" />
        <StatTile label="Cost" value={m?.cost_usd} prefix="$" decimals={4} loading={loading} hint="LLM spend" />
        <StatTile label="Cost / run" value={perRun} prefix="$" decimals={4} loading={loading} hint="average" />
      </div>
    </Reveal>
  )
}
