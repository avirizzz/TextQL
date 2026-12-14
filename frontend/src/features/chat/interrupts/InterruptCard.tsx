// Human-in-the-loop cards: clarify, approve_query, approve_write. Resume goes through the chat store.
import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { Check, PaperPlaneRight, Question, ShieldCheck, ShieldWarning, X } from '@phosphor-icons/react'
import type { InterruptData, InterruptOption } from '@/lib/types'
import { cn } from '@/lib/utils'
import { useChatStore } from '@/stores/chat'
import { ActionPasskeyCard } from '@/features/enterprise/ActionPasskeyCard'
import { SqlView } from '../CodeBlock'
import './interrupts.css'

/** Focus the card when it appears so Enter can approve without reaching for the mouse. */
function useAutoFocus() {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => ref.current?.focus({ preventScroll: false }), [])
  return ref
}

const enterOnSelf = (fn: () => void) => (e: KeyboardEvent<HTMLElement>) => {
  if (e.key === 'Enter' && e.target === e.currentTarget) {
    e.preventDefault()
    fn()
  }
}

export function InterruptCard({ data }: { data: InterruptData }) {
  if (data.kind === 'clarify') return <Clarify data={data} />
  if (data.kind === 'approve_write') {
    return data.action_id ? <ActionPasskeyCard key={data.action_id} data={data} id={data.action_id} /> : <ApproveWrite data={data} />
  }
  return <ApproveQuery data={data} />
}

function Clarify({ data }: { data: InterruptData }) {
  const resume = useChatStore((s) => s.resume)
  const [text, setText] = useState('')
  const opts: InterruptOption[] = (data.options ?? []).map((o) => (typeof o === 'string' ? { label: o, value: o } : o))
  const send = (answer: string) => answer.trim() && void resume({ answer: answer.trim() })
  return (
    <div className="intr-card intr-clarify" role="group" aria-label="Clarification needed">
      <div className="intr-head"><Question className="size-4" /><span className="eyebrow">Needs your input</span></div>
      <p className="intr-q">{data.question ?? data.message ?? 'Could you clarify?'}</p>
      {opts.length > 0 && (
        <div className="run-chips">
          {opts.map((o) => (
            <button key={o.value} type="button" className="follow-chip" onClick={() => send(o.value)}>{o.label}</button>
          ))}
        </div>
      )}
      <form className="intr-free" onSubmit={(e) => { e.preventDefault(); send(text) }}>
        <input
          className="intr-input" value={text} placeholder="Or type your own answer…" aria-label="Your answer"
          onChange={(e) => setText(e.target.value)}
        />
        <button type="submit" className="sql-act sql-act-run" disabled={!text.trim()}>
          <PaperPlaneRight className="size-3.5" /> Answer
        </button>
      </form>
    </div>
  )
}

function ApproveQuery({ data }: { data: InterruptData }) {
  const resume = useChatStore((s) => s.resume)
  const ref = useAutoFocus()
  const approve = () => void resume({ approved: true })
  const scans = data.plan?.full_scans ?? []
  return (
    <div
      ref={ref} tabIndex={0} className="intr-card intr-query" role="group" aria-label="Approve query"
      onKeyDown={enterOnSelf(approve)}
    >
      <div className="intr-head"><ShieldCheck className="size-4" /><span className="eyebrow">Approval required</span></div>
      <p className="intr-q">{data.reason ?? data.message ?? 'This query looks expensive. Run it anyway?'}</p>
      <div className="intr-stats">
        {data.plan && <span className="chip num">~{data.plan.est_rows_scanned.toLocaleString()} rows scanned</span>}
        {scans.map((t) => <span key={t} className="chip chip-warn mono">full scan: {t}</span>)}
      </div>
      {data.sql && <SqlView sql={data.sql} className="rounded-md" />}
      <div className="intr-actions">
        <span className="intr-hint"><kbd className="kbd">Enter</kbd> approves</span>
        <button type="button" className="sql-act sql-act-text" onClick={() => void resume({ approved: false })}>
          <X className="size-3.5" /> Cancel
        </button>
        <button type="button" className="sql-act sql-act-run" onClick={approve}><Check className="size-3.5" /> Approve</button>
      </div>
    </div>
  )
}

function ApproveWrite({ data }: { data: InterruptData }) {
  const resume = useChatStore((s) => s.resume)
  const [sql, setSql] = useState(data.sql ?? data.statements?.join(';\n') ?? '')
  const ref = useAutoFocus()
  const approve = () => void resume({ approved: true, sql })
  const danger = data.destructive === true
  return (
    <div
      ref={ref} tabIndex={0} className={cn('intr-card intr-write', danger && 'is-danger')} role="group"
      aria-label="Approve write" onKeyDown={enterOnSelf(approve)}
    >
      <div className="intr-head">
        <ShieldWarning className="size-4" /><span className="eyebrow">Write approval · sandbox</span>
        {danger && <span className="chip chip-danger">destructive</span>}
      </div>
      {danger && <p className="intr-warn">This will modify or remove data in your sandbox. Review before applying.</p>}
      {data.reason && <p className="intr-q">{data.reason}</p>}
      {data.changes?.length ? (
        <ul className="intr-changes" aria-label="What will change">
          {data.changes.map((c, i) => <li key={i} data-bad={c.destructive || undefined}>{c.summary}</li>)}
        </ul>
      ) : null}
      {data.statements?.length ? (
        <ol className="intr-stmts">
          {data.statements.map((s, i) => <li key={i} className="mono">{s}</li>)}
        </ol>
      ) : null}
      <textarea
        className="intr-sql" rows={Math.min(8, Math.max(3, sql.split('\n').length))} value={sql} spellCheck={false}
        aria-label="SQL to apply (editable)" onChange={(e) => setSql(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); approve() } }}
      />
      <div className="intr-actions">
        <span className="intr-hint"><kbd className="kbd">Enter</kbd> on card · <kbd className="kbd">⌘↵</kbd> in editor</span>
        <button type="button" className="sql-act sql-act-text" onClick={() => void resume({ approved: false })}>
          <X className="size-3.5" /> Reject
        </button>
        <button type="button" className={cn('sql-act sql-act-run', danger && 'sql-act-danger')} disabled={!sql.trim()} onClick={approve}>
          <Check className="size-3.5" /> Approve &amp; apply
        </button>
      </div>
    </div>
  )
}
