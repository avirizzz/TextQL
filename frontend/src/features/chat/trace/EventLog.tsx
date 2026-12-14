// Chronological event log with arrival timestamps; consecutive tokens are folded into one row.
import type { AgentEvent } from '@/lib/types'
import { fmtClock, fmtMs } from '../format'

interface Row { key: number; at: number; type: string; text: string; n?: number }

function summarize(ev: AgentEvent): string {
  switch (ev.type) {
    case 'run_started': return `run ${ev.data.run_id}`
    case 'node': return `${ev.data.node} ${ev.data.status}${ev.data.ms != null ? ` · ${fmtMs(ev.data.ms)}` : ''}`
    case 'plan': return `${ev.data.steps?.length ?? 0} steps${ev.data.intent ? ` · ${ev.data.intent}` : ''}`
    case 'tables': return (ev.data.tables ?? []).join(', ')
    case 'sql': return `attempt ${ev.data.attempt ?? 1}: ${ev.data.sql.replace(/\s+/g, ' ').slice(0, 90)}`
    case 'validation': return ev.data.ok ? 'ok' : `failed: ${(ev.data.errors ?? []).join('; ').slice(0, 100)}`
    case 'result': return `${ev.data.row_count} rows · ${fmtMs(ev.data.elapsed_ms)}`
    case 'chart': return ev.data.spec?.type ?? ev.data.type ?? 'chart'
    case 'shell': return `$ ${ev.data.command}`
    case 'interrupt': return ev.data.kind
    case 'answer': return ev.data.text.slice(0, 90)
    case 'usage': return `${(ev.data.tokens_in ?? 0) + (ev.data.tokens_out ?? 0)} tokens`
    case 'error': return ev.data.message
    case 'done': return ev.data.status ?? 'done'
    default: return ''
  }
}

function toRows(events: AgentEvent[], times: number[]): Row[] {
  const t0 = times[0] ?? 0
  const rows: Row[] = []
  events.forEach((ev, i) => {
    const at = (times[i] ?? t0) - t0
    if (ev.type === 'token') {
      const prev = rows[rows.length - 1]
      const n = (prev?.type === 'token' ? (prev.n ?? 0) : 0) + (ev.data.text?.length ?? 0)
      if (prev?.type === 'token') Object.assign(prev, { n, text: `${n} chars streamed` })
      else rows.push({ key: i, at, type: 'token', n, text: `${n} chars streamed` })
      return
    }
    rows.push({ key: i, at, type: ev.type, text: summarize(ev) })
  })
  return rows
}

export function EventLog({ events, times }: { events: AgentEvent[]; times: number[] }) {
  const rows = toRows(events, times)
  return (
    <ol className="elog" aria-label="Event log">
      {rows.map((r) => (
        <li key={r.key} className="elog-row">
          <span className="elog-t num" title={times[r.key] ? fmtClock(times[r.key]) : undefined}>+{fmtMs(r.at)}</span>
          <span className="elog-type" data-type={r.type}>{r.type}</span>
          <span className="elog-text">{r.text}</span>
        </li>
      ))}
    </ol>
  )
}
