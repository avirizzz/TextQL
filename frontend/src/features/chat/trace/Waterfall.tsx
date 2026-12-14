// Mini waterfall: one bar per node positioned by arrival time.
import { cn } from '@/lib/utils'
import type { NodeStep } from '../derive'
import { fmtMs } from '../format'

export function Waterfall({ nodes, times }: { nodes: NodeStep[]; times: number[] }) {
  if (!nodes.length || !times.length) return <p className="trace-empty">No node timings yet.</p>
  const t0 = times[0]
  const last = times[times.length - 1] - t0
  const bars = nodes.map((n) => {
    const start = (times[n.at] ?? t0) - t0
    const dur = n.ms ?? Math.max(0, last - start)
    return { n, start, dur }
  })
  const span = Math.max(1, ...bars.map((b) => b.start + b.dur))
  return (
    <ol className="wf" aria-label="Node durations">
      {bars.map(({ n, start, dur }, i) => (
        <li key={`${n.node}-${n.at}`} className="wf-row">
          <span className="wf-label">{n.label}</span>
          <span className="wf-track">
            <span
              className={cn('wf-bar', n.status === 'running' && 'is-running')}
              data-i={i % 5}
              style={{ left: `${(start / span) * 100}%`, width: `${Math.max(1.5, (dur / span) * 100)}%` }}
            />
          </span>
          <span className="wf-ms num">{n.status === 'running' ? '…' : fmtMs(n.ms ?? dur)}</span>
        </li>
      ))}
    </ol>
  )
}
