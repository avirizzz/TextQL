import type { MetricsSummary } from '@/lib/types'
import { Reveal } from './Page'

const TONE: Record<string, string> = { success: 'var(--success)', error: 'var(--destructive)', cancelled: 'var(--warning)' }

function Breakdown({ title, data, colored }: { title: string; data: Record<string, number>; colored?: boolean }) {
  const rows = Object.entries(data).sort((a, b) => b[1] - a[1])
  const total = rows.reduce((s, [, n]) => s + n, 0) || 1
  return (
    <div className="panel p-4">
      <h3 className="section-title mb-3">{title}</h3>
      {!rows.length && <p className="text-xs text-muted-foreground">No data yet.</p>}
      <ul className="flex flex-col gap-2.5">
        {rows.map(([k, n], i) => (
          <li key={k}>
            <div className="mb-1 flex items-center justify-between gap-2 text-xs">
              <span className="mono truncate">{k}</span>
              <span className="num text-muted-foreground">{n} · {Math.round((n / total) * 100)}%</span>
            </div>
            <div className="brk-track" role="presentation">
              <div
                className="brk-fill"
                style={{ width: `${(n / total) * 100}%`, background: colored ? TONE[k] : `var(--chart-${(i % 5) + 1})` }}
              />
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function BreakdownCards({ m }: { m: MetricsSummary }) {
  return (
    <Reveal i={3}>
      <div className="grid gap-3 md:grid-cols-3">
        <Breakdown title="By intent" data={m.by_intent} />
        <Breakdown title="By status" data={m.by_status} colored />
        <Breakdown title="By model" data={m.by_model} />
      </div>
    </Reveal>
  )
}
