// Under-answer metadata: confidence bar, caveats callout, source chips, follow-up suggestions.
import { BookOpen, Brain, Database, FileText, Globe, Lightbulb, PencilSimpleLine, Sparkle, Table, Warning } from '@phosphor-icons/react'
import type { AnswerData, SourceRef } from '@/lib/types'
import { cn } from '@/lib/utils'
import { pct } from '../format'

const SRC_ICON: Record<SourceRef['kind'], typeof Table> = {
  table: Table, write: PencilSimpleLine, database: Database, document: FileText, glossary: BookOpen, example: FileText, web: Globe, memory: Brain,
}

export function AnswerMeta({ a, onAsk, disabled }: { a: AnswerData; onAsk: (q: string) => void; disabled: boolean }) {
  const conf = a.confidence != null ? pct(a.confidence) : null
  const tone = conf == null ? '' : conf >= 75 ? 'high' : conf >= 45 ? 'mid' : 'low'
  return (
    <div className="ans-meta">
      {conf != null && (
        <div className="ans-conf" data-tone={tone}>
          <span className="eyebrow">Confidence</span>
          <span className="ans-conf-bar"><i style={{ width: `${conf}%` }} /></span>
          <span className="num">{conf}%</span>
        </div>
      )}
      {a.caveats?.length ? (
        <div className="ans-caveats" role="note">
          <Warning className="size-4 shrink-0" />
          <ul>{a.caveats.map((c, i) => <li key={i}>{c}</li>)}</ul>
        </div>
      ) : null}
      {a.sources?.length ? (
        <div className="ans-sources">
          <span className="eyebrow">Sources</span>
          <ul>
            {a.sources.map((s, i) => {
              const Icon = SRC_ICON[s.kind] ?? FileText
              return (
                <li key={i} className="source-row">
                  <Icon className="size-3.5 shrink-0" />
                  <span className="source-label">{s.label}</span>
                  {s.detail && <code className="source-detail" title={s.detail}>{s.detail}</code>}
                </li>
              )
            })}
          </ul>
        </div>
      ) : null}
      {a.followups?.length ? (
        <div className="ans-follow">
          <span className="eyebrow"><Lightbulb className="mr-1 inline size-3" />Follow up</span>
          <div className="run-chips">
            {a.followups.map((f) => (
              <button key={f} type="button" className={cn('follow-chip')} disabled={disabled} onClick={() => onAsk(f)}>
                <Sparkle className="size-3" /> {f}
              </button>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  )
}
