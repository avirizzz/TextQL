// One SQL attempt: highlighted SQL, confidence, assumptions, validation badges and actions.
import { useState } from 'react'
import { CaretRight, Code, NotePencil, Play, SpinnerGap, Warning } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import { cn } from '@/lib/utils'
import { useWorkspaceStore } from '@/stores/workspace'
import { CopyButton, SqlView } from '../CodeBlock'
import type { Attempt } from '../derive'
import { pct } from '../format'
import { ResultPreview } from './ResultPreview'
import { ValidationBadges } from './ValidationBadges'

export function SqlCard({ a, final, retried }: { a: Attempt; final: boolean; retried: boolean }) {
  const failed = a.validation?.ok === false
  const [manual, setManual] = useState<boolean | null>(null)
  const open = manual ?? final
  const [running, setRunning] = useState(false)
  const ds = useWorkspaceStore((s) => s.activeDatasourceId)
  const conf = a.sql.confidence != null ? pct(a.sql.confidence) : null

  const edit = () => {
    const ws = useWorkspaceStore.getState()
    ws.setEditorSql(a.sql.sql)
    ws.setWorkbenchTab('sql')
  }
  const run = async () => {
    if (!ds) return toast.error('Select a datasource first')
    const ws = useWorkspaceStore.getState()
    ws.setEditorSql(a.sql.sql)
    setRunning(true)
    try {
      const r = await api.runSql(ds, a.sql.sql)
      if (r.kind === 'approval') {
        ws.setWorkbenchTab('sql')
        return toast.warning('This statement needs approval: review it in the SQL editor.')
      }
      if ('result' in r.data) {
        ws.setLastResult(r.data.result)
        ws.setLastWrite(null)
        ws.setWorkbenchTab('results')
      } else {
        ws.setLastWrite(r.data.write)
        ws.setWorkbenchTab('results')
      }
    } catch (e) {
      toast.error(errorMessage(e))
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className={cn('sql-card', failed && 'sql-card-failed')} data-final={final}>
      <button type="button" className="sql-card-head" aria-expanded={open} onClick={() => setManual(!open)}>
        <CaretRight className={cn('size-3.5 transition-transform', open && 'rotate-90')} />
        <Code className="size-3.5 text-primary" />
        <span className="eyebrow">SQL</span>
        <span className="chip num">attempt {a.attempt}</span>
        {retried && <span className="chip chip-warn"><Warning className="size-3" /> corrected</span>}
        {conf != null && (
          <span className="sql-conf" title={`Generator confidence ${conf}%`}>
            <span className="sql-conf-bar"><i style={{ width: `${conf}%` }} /></span>
            <span className="num">{conf}%</span>
          </span>
        )}
      </button>
      {open && (
        <>
          {a.sql.sql && <SqlView sql={a.sql.sql} />}
          {a.sql.assumptions?.length ? (
            <ul className="sql-assumptions">
              {a.sql.assumptions.map((x, i) => <li key={i}>{x}</li>)}
            </ul>
          ) : null}
          {a.sql.explanation && <p className="sql-explain">{a.sql.explanation}</p>}
          <div className="sql-actions">
            <ValidationBadges v={a.validation} />
            <span className="grow" />
            <CopyButton text={a.sql.sql} className="sql-act" />
            <button type="button" className="sql-act sql-act-text" onClick={edit}>
              <NotePencil className="size-3.5" /> SQL Editor
            </button>
            <button type="button" className="sql-act sql-act-run" disabled={running || !a.sql.sql} onClick={run}>
              {running ? <SpinnerGap className="size-3.5 animate-spin" /> : <Play className="size-3.5" weight="fill" />} Run
            </button>
          </div>
        </>
      )}
      {a.result && <ResultPreview r={a.result} />}
    </div>
  )
}
