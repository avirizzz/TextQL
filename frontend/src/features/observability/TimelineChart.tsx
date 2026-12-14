import { Bar, CartesianGrid, ComposedChart, Line, XAxis, YAxis } from 'recharts'
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from '@/components/ui/chart'
import { parseTs } from '@/lib/utils'
import { Pulse } from '@phosphor-icons/react'
import type { MetricsSummary } from '@/lib/types'
import { fmtMs } from './format'
import { EmptyState } from './Page'

const CONFIG = {
  runs: { label: 'Runs', color: 'var(--chart-1)' },
  errors: { label: 'Errors', color: 'var(--chart-5)' },
  p95_ms: { label: 'p95 latency', color: 'var(--chart-2)' },
} satisfies ChartConfig

function tick(bucket: string, hours: number) {
  const d = parseTs(bucket)
  return hours > 24
    ? d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
    : d.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
}

export function TimelineChart({ timeline, hours }: { timeline: MetricsSummary['timeline']; hours: number }) {
  if (!timeline.length) {
    return <EmptyState icon={Pulse} title="No runs in this window">Ask a question and the timeline fills in.</EmptyState>
  }
  return (
    <div className="panel p-4">
      <div className="section-head">
        <h3 className="section-title">Runs, errors and p95 latency</h3>
        <span className="eyebrow">auto-refresh 15s</span>
      </div>
      <ChartContainer config={CONFIG} className="obs-chart">
        <ComposedChart data={timeline} margin={{ left: 0, right: 0, top: 8 }}>
          <CartesianGrid vertical={false} strokeDasharray="3 3" />
          <XAxis dataKey="bucket" tickFormatter={(v: string) => tick(v, hours)} tickLine={false} axisLine={false} minTickGap={24} />
          <YAxis yAxisId="n" allowDecimals={false} tickLine={false} axisLine={false} width={28} />
          <YAxis yAxisId="ms" orientation="right" tickFormatter={fmtMs} tickLine={false} axisLine={false} width={52} />
          <ChartTooltip content={<ChartTooltipContent labelFormatter={(v) => tick(String(v), hours)} />} />
          <Bar yAxisId="n" dataKey="runs" fill="var(--color-runs)" radius={[3, 3, 0, 0]} />
          <Bar yAxisId="n" dataKey="errors" fill="var(--color-errors)" radius={[3, 3, 0, 0]} />
          <Line yAxisId="ms" dataKey="p95_ms" stroke="var(--color-p95_ms)" strokeWidth={2} dot={false} type="monotone" />
        </ComposedChart>
      </ChartContainer>
    </div>
  )
}
