// Collapsible timeline of agent nodes: spinner while running, duration chip when ended.
import { useState } from 'react'
import { CaretRight, Check, GitBranch, SpinnerGap } from '@phosphor-icons/react'
import { cn } from '@/lib/utils'
import type { NodeStep } from '../derive'
import { fmtMs } from '../format'

export function AgentTrace({ nodes, live }: { nodes: NodeStep[]; live: boolean }) {
  const [manual, setManual] = useState<boolean | null>(null)
  const open = manual ?? live
  if (!nodes.length) return null
  const total = nodes.reduce((a, n) => a + (n.ms ?? 0), 0)
  const running = nodes.find((n) => n.status === 'running')

  return (
    <div className="run-trace">
      <button type="button" className="run-trace-head" aria-expanded={open} onClick={() => setManual(!open)}>
        <CaretRight className={cn('size-3.5 transition-transform', open && 'rotate-90')} />
        <GitBranch className="size-3.5 text-primary" />
        <span className="eyebrow">Agent trace</span>
        <span className="run-trace-sum">{running ? running.label : `${nodes.length} steps`}</span>
        {!live && total > 0 && <span className="chip num">{fmtMs(total)}</span>}
      </button>
      {open && (
        <ol className="run-trace-list">
          {nodes.map((n, i) => (
            <li key={`${n.node}-${n.at}`} className="run-trace-row" data-status={n.status}>
              <span className="run-trace-icon">
                {n.status === 'running' ? (
                  <SpinnerGap className="size-3.5 animate-spin" />
                ) : (
                  <Check className="size-3.5" />
                )}
                {i < nodes.length - 1 && <span className="run-trace-line" />}
              </span>
              <span className="run-trace-label">{n.label}</span>
              {n.ms != null && <span className="chip num">{fmtMs(n.ms)}</span>}
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
