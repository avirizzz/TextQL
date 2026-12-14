import { splitMs } from '@/features/observability/format'
import { Reveal } from '@/features/observability/Page'
import { StatTile } from '@/features/observability/StatTile'
import type { EvalView } from './evalReport'

export function EvalMetrics({ report }: { report: EvalView }) {
  const m = report.metrics
  const p50 = m.p50 == null ? null : splitMs(m.p50)
  const p95 = m.p95 == null ? null : splitMs(m.p95)
  return (
    <Reveal i={1}>
      <div className="stat-grid">
        <StatTile label="Execution accuracy" value={m.accuracy} decimals={1} suffix="%"
          tone={m.accuracy == null ? undefined : m.accuracy >= 80 ? 'good' : m.accuracy < 50 ? 'bad' : undefined}
          hint={`${report.passed} of ${report.total} questions`} />
        <StatTile label="Table recall" value={m.tableRecall} decimals={1} suffix="%" hint="right tables retrieved" />
        <StatTile label="Hallucination rate" value={m.hallucination} decimals={1} suffix="%"
          tone={m.hallucination != null && m.hallucination > 5 ? 'bad' : undefined} hint="unknown tables / columns" />
        <StatTile label="Avg retries" value={m.retries} decimals={2} hint="self-correction loops" />
        <StatTile label="Latency p50" value={p50?.value} decimals={p50?.decimals} suffix={p50?.unit} hint="median" />
        <StatTile label="Latency p95" value={p95?.value} decimals={p95?.decimals} suffix={p95?.unit} hint="slowest 5%" />
        <StatTile label="Cost / question" value={m.cost} prefix="$" decimals={4} hint="LLM spend" />
        <StatTile label="Questions" value={report.total} hint={report.generatedAt ? `run ${report.generatedAt.slice(0, 16).replace('T', ' ')}` : undefined} />
      </div>
    </Reveal>
  )
}
