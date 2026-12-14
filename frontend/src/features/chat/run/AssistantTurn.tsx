// One assistant turn: trace, plan, tables, SQL attempts, results, shell, interrupt/error, answer, meta, feedback.
import { useMemo } from 'react'
import type { AgentEvent, ErrorData, InterruptData } from '@/lib/types'
import { derive } from '../derive'
import { InterruptCard } from '../interrupts/InterruptCard'
import { Markdown } from '../Markdown'
import { AgentTrace } from './AgentTrace'
import { AssistantFrame, type TurnStatus } from './AssistantFrame'
import { AnswerMeta } from './AnswerMeta'
import { ErrorCard } from './ErrorCard'
import { Feedback } from './Feedback'
import { PlanSteps, TableChips } from './PlanTables'
import { ChartHint } from './ResultPreview'
import { ShellBlock } from './ShellBlock'
import { SqlCard } from './SqlCard'
import { UsageFooter } from './UsageFooter'

interface Props {
  events: AgentEvent[]
  /** Final or streaming answer markdown. */
  text: string
  live: boolean
  runId: string | null
  /** Pending interrupt to render (only the live turn passes it). */
  interrupt?: InterruptData | null
  /** Transport-level error not present in the event list. */
  error?: ErrorData | null
  onAsk: (q: string) => void
  onRetry?: () => void
}

export function AssistantTurn({ events, text, live, runId, interrupt, error, onAsk, onRetry }: Props) {
  const d = useMemo(() => derive(events), [events])
  const err = d.error ?? error ?? null
  const finished = !live && !interrupt
  const progress = d.result ? (d.plan?.steps.length ?? 1) - 1 : d.attempts.length ? Math.ceil((d.plan?.steps.length ?? 0) / 2) : 0

  let status: TurnStatus | undefined
  if (interrupt) status = interrupt.kind === 'clarify' ? 'clarification' : 'approval'
  else if (err) status = 'error'
  else if (live) status = 'running'
  const hasEvidence = !!(d.nodes.length || d.plan || d.tables || d.attempts.length || d.chart || d.shells.length)

  return (
    <AssistantFrame status={status}>
      {interrupt && <InterruptCard data={interrupt} />}
      {err && <ErrorCard e={err} onRetry={onRetry} />}
      {text && (
        <div className="turn-answer">
          <Markdown text={text} />
          {live && <span className="turn-caret" aria-hidden />}
        </div>
      )}
      {hasEvidence && (
        <div className="turn-evidence" data-after-answer={!!text}>
          <AgentTrace nodes={d.nodes} live={live} />
          {d.plan && <PlanSteps plan={d.plan} done={finished && !err} progress={progress} />}
          {d.tables && <TableChips data={d.tables} />}
          {d.attempts.map((a, i) => (
            <SqlCard
              key={`${a.attempt}-${i}`} a={a} final={i === d.attempts.length - 1}
              retried={i < d.attempts.length - 1}
            />
          ))}
          {d.chart && <ChartHint spec={d.chart} />}
          {d.shells.map((s, i) => <ShellBlock key={i} s={s} />)}
        </div>
      )}
      {d.answer && finished && <AnswerMeta a={d.answer} onAsk={onAsk} disabled={false} />}
      {finished && (d.usage || (runId && text)) && (
        <div className="turn-foot">
          {d.usage && <UsageFooter u={d.usage} />}
          <span className="grow" />
          {runId && text && !err && <Feedback runId={runId} />}
        </div>
      )}
    </AssistantFrame>
  )
}
