// What happened at the selected step, in readable key/value form.
import { KIND_LABEL, STAGES, stageOf } from './stages'
import type { Step } from './types'

const show = (v: unknown) => (typeof v === 'string' ? v : JSON.stringify(v, null, 2))

export function StepDetail({ step }: { step?: Step }) {
  if (!step) return <div className="detail empty">Press play to replay the request step by step.</div>
  const stage = STAGES.find((s) => s.id === stageOf(step.component))
  const entries = Object.entries(step.detail).filter(([, v]) => v !== undefined && v !== null && v !== '')
  return (
    <div className="detail" data-stage={stageOf(step.component)}>
      <p className="eyebrow">{stage?.title ?? step.component} · {stage?.tech}</p>
      <h3>{step.kind === 'event' ? String(step.detail.type ?? 'event') : KIND_LABEL[step.kind]}: {step.label}</h3>
      <dl>
        {entries.map(([k, v]) => (
          <div key={k}>
            <dt>{k.replace(/_/g, ' ')}</dt>
            <dd className={typeof v === 'string' && v.length > 60 ? 'long' : undefined}>{show(v)}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}
