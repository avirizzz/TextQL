// Chronological list of revealed steps; click one to jump there.
import { useEffect, useRef } from 'react'
import { KIND_LABEL, stageOf } from './stages'
import type { Step } from './types'

interface Props { steps: Step[]; idx: number; onSeek: (i: number) => void }

export function StepLog({ steps, idx, onSeek }: Props) {
  const active = useRef<HTMLLIElement>(null)
  useEffect(() => { active.current?.scrollIntoView({ block: 'nearest' }) }, [idx])
  return (
    <ol className="log">
      {steps.map((s, i) => (
        <li key={i} ref={i === idx ? active : undefined} data-state={i === idx ? 'active' : i < idx ? 'done' : 'future'}
          data-stage={stageOf(s.component)}>
          <button type="button" onClick={() => onSeek(i)}>
            <span className="t">+{(s.t / 1000).toFixed(2)}s</span>
            <span className="k">{s.kind === 'event' ? String(s.detail.type ?? 'event') : KIND_LABEL[s.kind]}</span>
            <span className="l">{s.label}</span>
          </button>
        </li>
      ))}
    </ol>
  )
}
