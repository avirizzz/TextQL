// Error card: recoverable retry, plus the manual-mode card (llm_unavailable) with suggested tables.
import { ArrowCounterClockwise, TerminalWindow, WarningCircle } from '@phosphor-icons/react'
import type { ErrorData } from '@/lib/types'
import { useWorkspaceStore } from '@/stores/workspace'

export function ErrorCard({ e, onRetry }: { e: ErrorData; onRetry?: () => void }) {
  if (e.code === 'llm_unavailable') return <ManualMode e={e} />
  return (
    <div className="err-card" role="alert">
      <WarningCircle className="size-4 shrink-0" />
      <div className="min-w-0 flex-1">
        <div className="err-title">Something went wrong{e.code ? <span className="mono"> · {e.code}</span> : null}</div>
        <p className="err-msg">{e.message}</p>
        {e.suggestions?.length ? <ul className="err-sugg">{e.suggestions.map((s, i) => <li key={i}>{s}</li>)}</ul> : null}
      </div>
      {(e.recoverable ?? true) && onRetry && (
        <button type="button" className="sql-act sql-act-text" onClick={onRetry}>
          <ArrowCounterClockwise className="size-3.5" /> Retry
        </button>
      )}
    </div>
  )
}

function ManualMode({ e }: { e: ErrorData }) {
  const tables = e.tables ?? e.suggestions ?? []
  const ws = useWorkspaceStore.getState
  return (
    <div className="err-card err-manual" role="status">
      <TerminalWindow className="size-4 shrink-0" />
      <div className="min-w-0 flex-1">
        <div className="err-title">Manual mode: no LLM configured</div>
        <p className="err-msg">{e.message || 'The language model is unavailable, so SQL can’t be generated automatically.'}</p>
        {tables.length > 0 && (
          <div className="run-chips">
            {tables.map((t) => (
              <button
                key={t} type="button" className="table-chip mono"
                onClick={() => { ws().setHighlight({ tables: [t], columns: {} }); ws().setWorkbenchTab('schema') }}
              >
                {t}
              </button>
            ))}
          </div>
        )}
        <button type="button" className="sql-act sql-act-run mt-2" onClick={() => ws().setWorkbenchTab('sql')}>
          Open the SQL editor
        </button>
      </div>
    </div>
  )
}
