// All editor actions (run / validate / plan / fix / explain / transpile) and their transient state.
import { useCallback, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import type {
  ApprovalRequired, Dialect, ExplainResponse, FixResponse, PlanResult, TranspileResult, ValidationResult,
} from '@/lib/types'
import { useWorkspaceStore } from '@/stores/workspace'

export interface SqlSource {
  sql: string
  /** Replace the SQL that was read (the selection, or the whole buffer). */
  apply: (sql: string) => void
}
export interface FixProposal extends FixResponse { before: string; apply: (sql: string) => void }
export interface TranspileState { target: Dialect; result: TranspileResult; sql: string }
type Busy = 'run' | 'validate' | 'plan' | 'fix' | 'explain' | 'transpile' | null

export function useSqlActions(read: () => SqlSource) {
  const qc = useQueryClient()
  const [busy, setBusy] = useState<Busy>(null)
  const [validation, setValidation] = useState<ValidationResult | null>(null)
  const [plan, setPlan] = useState<PlanResult | null>(null)
  const [fix, setFix] = useState<FixProposal | null>(null)
  const [explain, setExplain] = useState<ExplainResponse | null>(null)
  const [transpile, setTranspile] = useState<TranspileState | null>(null)
  const [approval, setApproval] = useState<(ApprovalRequired & { sql: string; datasourceRevision: number }) | null>(null)

  const clearAnalysis = useCallback(() => {
    setValidation(null)
    setPlan(null)
  }, [])

  /** Runs `fn` with the current datasource + SQL, tracking the busy state and surfacing errors. */
  const guarded = useCallback(
    async <T,>(kind: Exclude<Busy, null>, fn: (ds: string, src: SqlSource) => Promise<T>): Promise<T | undefined> => {
      const { activeDatasourceId: ds, datasourceRevision } = useWorkspaceStore.getState()
      const src = read()
      if (!ds) return void toast.error('Select a datasource first')
      if (!src.sql.trim()) return void toast.info('The editor is empty')
      setBusy(kind)
      try {
        return await fn(ds, src)
      } catch (e) {
        if (useWorkspaceStore.getState().datasourceRevision !== datasourceRevision) return
        const msg = errorMessage(e)
        if (kind === 'run') {
          const ws = useWorkspaceStore.getState()
          ws.setLastError(msg)
          ws.setWorkbenchTab('results')
        }
        toast.error(`${kind[0].toUpperCase()}${kind.slice(1)} failed`, { description: msg })
      } finally {
        setBusy(null)
      }
    },
    [read],
  )

  const refreshSchema = useCallback(
    (ds: string) => {
      void qc.invalidateQueries({ queryKey: ['schema', ds] })
      void useWorkspaceStore.getState().loadSchema(ds, true)
    },
    [qc],
  )

  const execute = useCallback(
    (sql: string, approved?: { token: string; datasourceRevision: number }) =>
      guarded('run', async (ds) => {
        const ws = useWorkspaceStore.getState()
        if (approved && approved.datasourceRevision !== ws.datasourceRevision) return
        const res = await api.runSql(ds, sql, approved?.token)
        if (useWorkspaceStore.getState().datasourceRevision !== ws.datasourceRevision) {
          if (res.kind === 'ok' && 'write' in res.data) refreshSchema(ds)
          return
        }
        if (res.kind === 'approval') return setApproval({ ...res.data, sql, datasourceRevision: ws.datasourceRevision })
        setApproval(null)
        if ('write' in res.data) {
          ws.setLastWrite(res.data.write)
          ws.setLastError(null)
          ws.setWorkbenchTab('results')
          toast.success(`${res.data.write.rows_affected} rows affected`, {
            description: `${res.data.write.statements} statement(s) in ${res.data.write.elapsed_ms.toFixed(0)} ms`,
          })
          refreshSchema(ds)
        } else {
          ws.setLastWrite(null)
          ws.setLastResult(res.data.result, sql)
          ws.setWorkbenchTab('results')
        }
      }),
    [guarded, refreshSchema],
  )

  const run = useCallback(() => {
    const { sql } = read()
    if (sql.trim()) void execute(sql)
    else toast.info('The editor is empty')
  }, [read, execute])

  const approve = useCallback(() => approval && execute(approval.sql, {
    token: approval.approval_token, datasourceRevision: approval.datasourceRevision,
  }), [approval, execute])

  const validate = useCallback(
    () => guarded('validate', async (ds, s) => setValidation(await api.validateSql(ds, s.sql))),
    [guarded],
  )
  const planSql = useCallback(() => guarded('plan', async (ds, s) => setPlan(await api.planSql(ds, s.sql))), [guarded])
  const explainSql = useCallback(
    () => guarded('explain', async (ds, s) => setExplain(await api.explainSql(ds, s.sql))),
    [guarded],
  )
  const fixSql = useCallback(
    () =>
      guarded('fix', async (ds, s) => {
        const error = useWorkspaceStore.getState().lastError ?? validation?.errors.join('; ') ?? ''
        const r = await api.fixSql(ds, s.sql, error)
        setFix({ ...r, before: s.sql, apply: s.apply })
      }),
    [guarded, validation],
  )
  const transpileSql = useCallback(
    (target: Dialect) =>
      guarded('transpile', async (ds, s) => {
        const source = useWorkspaceStore.getState().datasources.find((d) => d.id === ds)?.dialect ?? 'sqlite'
        setTranspile({ target, sql: s.sql, result: await api.transpile(s.sql, source, target, true) })
      }),
    [guarded],
  )

  return {
    busy, validation, plan, fix, explain, transpile, approval, clearAnalysis,
    run, validate, planSql, explainSql, fixSql, transpileSql, approve,
    closeFix: () => setFix(null),
    closeExplain: () => setExplain(null),
    closeTranspile: () => setTranspile(null),
    closeApproval: () => setApproval(null),
  }
}
export type SqlActions = ReturnType<typeof useSqlActions>
