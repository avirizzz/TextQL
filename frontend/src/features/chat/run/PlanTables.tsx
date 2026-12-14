// Plan checklist + retrieved-table chips (click → highlight in schema tab).
import { Check, CircleDashed, Database, ListChecks } from '@phosphor-icons/react'
import { toast } from 'sonner'
import type { PlanData, TablesData } from '@/lib/types'
import { cn } from '@/lib/utils'
import { useWorkspaceStore } from '@/stores/workspace'

export function PlanSteps({ plan, done, progress }: { plan: PlanData; done: boolean; progress: number }) {
  if (!plan.steps?.length) return null
  return (
    <div className="run-section">
      <div className="run-section-head">
        <ListChecks className="size-3.5 text-primary" />
        <span className="eyebrow">Plan</span>
        {plan.intent && <span className="chip">{plan.intent}</span>}
      </div>
      <ul className="run-plan">
        {plan.steps.map((s, i) => {
          const ok = done || i < progress
          return (
            <li key={`${i}-${s}`} data-ok={ok}>
              {ok ? <Check className="size-3.5" /> : <CircleDashed className="size-3.5" />}
              <span>{s}</span>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export function TableChips({ data }: { data: TablesData }) {
  const setHighlight = useWorkspaceStore((s) => s.setHighlight)
  const setTab = useWorkspaceStore((s) => s.setWorkbenchTab)
  if (!data.tables?.length) return null
  const open = (t: string) => {
    setHighlight({ tables: [t], columns: data.columns?.[t] ? { [t]: data.columns[t] } : {} })
    setTab('schema')
    toast.message(`Showing ${t} in schema`, { duration: 1400 })
  }
  return (
    <div className="run-section">
      <div className="run-section-head">
        <Database className="size-3.5 text-primary" />
        <span className="eyebrow">Retrieved tables</span>
      </div>
      <div className="run-chips">
        {data.tables.map((t) => {
          const score = data.scores?.[t]
          return (
            <button
              key={t}
              type="button"
              className={cn('table-chip mono')}
              title={data.reasons?.[t] ?? 'Show in schema'}
              onClick={() => open(t)}
            >
              {t}
              {score != null && <span className="num table-chip-score">{score.toFixed(2)}</span>}
            </button>
          )
        })}
      </div>
    </div>
  )
}
