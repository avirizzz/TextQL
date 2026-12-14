// Under-answer metadata: confidence bar, caveats callout, source chips, follow-up suggestions.
import { BookOpen, Brain, FileText, Globe, Lightbulb, Sparkles, Table2, TriangleAlert } from 'lucide-react'
import type { AnswerData, SourceRef } from '@/lib/types'
import { cn } from '@/lib/utils'
import { pct } from '../format'

const SRC_ICON: Record<SourceRef['kind'], typeof Table2> = {
  table: Table2, glossary: BookOpen, example: FileText, web: Globe, memory: Brain,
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
          <TriangleAlert className="size-4 shrink-0" />
          <ul>{a.caveats.map((c, i) => <li key={i}>{c}</li>)}</ul>
        </div>
      ) : null}
      {a.sources?.length ? (
        <div className="run-chips">
          {a.sources.map((s, i) => {
            const Icon = SRC_ICON[s.kind] ?? FileText
            return (
              <span key={i} className="source-chip" title={s.detail}>
                <Icon className="size-3" /> {s.label}
              </span>
            )
          })}
        </div>
      ) : null}
      {a.followups?.length ? (
        <div className="ans-follow">
          <span className="eyebrow"><Lightbulb className="mr-1 inline size-3" />Follow up</span>
          <div className="run-chips">
            {a.followups.map((f) => (
              <button key={f} type="button" className={cn('follow-chip')} disabled={disabled} onClick={() => onAsk(f)}>
                <Sparkles className="size-3" /> {f}
              </button>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  )
}
