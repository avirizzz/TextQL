// Pure reducer for live agent runs + side effects that make the workbench react to events.
import { queryClient } from '@/lib/queryClient'
import type { AgentEvent, ChartSpec, ErrorData, InterruptData, UsageData } from '@/lib/types'
import { useWorkspaceStore } from './workspace'

export type RunStatus = 'idle' | 'streaming' | 'interrupted' | 'error'

export interface LiveRun {
  runId: string | null
  status: RunStatus
  /** Ordered events of the current run (trace panel reads this). */
  events: AgentEvent[]
  /** Arrival time (epoch ms) of each event, parallel to `events`. */
  times: number[]
  /** Answer text streamed so far (token events), replaced by the final `answer`. */
  answerText: string
  finalAnswer: string | null
  pendingInterrupt: InterruptData | null
  error: ErrorData | null
  usage: UsageData | null
  abort: AbortController | null
}

export const EMPTY_RUN: LiveRun = {
  runId: null, status: 'idle', events: [], times: [], answerText: '', finalAnswer: null,
  pendingInterrupt: null, error: null, usage: null, abort: null,
}

export function newRun(abort: AbortController): LiveRun {
  return { ...EMPTY_RUN, status: 'streaming', abort }
}

export function reduceRun(run: LiveRun, ev: AgentEvent): LiveRun {
  const next: LiveRun = { ...run, events: [...run.events, ev], times: [...run.times, Date.now()] }
  switch (ev.type) {
    case 'run_started':
      next.runId = ev.data.run_id
      break
    case 'token':
      next.answerText = run.answerText + (ev.data.text ?? '')
      break
    case 'answer':
      next.finalAnswer = ev.data.text
      next.answerText = ev.data.text
      break
    case 'interrupt':
      next.status = 'interrupted'
      next.pendingInterrupt = ev.data
      break
    case 'usage':
      next.usage = ev.data
      break
    case 'error':
      next.status = 'error'
      next.error = ev.data
      break
    case 'done':
      if (next.status === 'streaming') next.status = 'idle'
      break
  }
  return next
}

export function chartOf(d: { spec?: ChartSpec } & Partial<ChartSpec>): ChartSpec | null {
  if (d.spec) return d.spec
  return d.type ? { type: d.type, x: d.x ?? null, y: d.y ?? [], series: d.series ?? null, title: d.title ?? '' } : null
}

/** Push workbench-relevant events into the workspace store (only for the visible thread). */
export function syncWorkspace(threadId: string, ev: AgentEvent) {
  const ws = useWorkspaceStore.getState()
  if (ws.activeThreadId !== threadId) return
  switch (ev.type) {
    case 'sql':
      ws.setEditorSql(ev.data.sql)
      break
    case 'result':
      ws.setLastResult({
        columns: ev.data.columns, rows: ev.data.rows, row_count: ev.data.row_count,
        truncated: ev.data.truncated, elapsed_ms: ev.data.elapsed_ms,
      })
      ws.setLastWrite(null)
      // Stay on the diagram while the agent is pointing at something; the chat shows a result preview
      if (!ws.schemaFocus) ws.setWorkbenchTab('results')
      break
    case 'chart': {
      const spec = chartOf(ev.data)
      if (spec) ws.setChartSpec(spec)
      break
    }
    case 'validation':
      // Highlight only the tables the final SQL really uses (retrieved candidates stay as chips in chat)
      if (ev.data.ok && ev.data.tables?.length && ws.schemaFocus?.mode !== 'preview') {
        ws.setHighlight({ tables: ev.data.tables, columns: {} })
        ws.setSchemaFocus({ mode: 'focus', note: '', reasons: {}, changes: [] })
      }
      break
    case 'answer':
      if (ev.data.open_datasource) {
        const id = ev.data.open_datasource
        void ws.loadDatasources().then(() => useWorkspaceStore.getState().setActiveDatasource(id))
      }
      break
    case 'schema': {
      // A pending project draft stays on the diagram until it is built, changed or dismissed
      if (ev.data.mode === 'focus' && ws.schemaFocus?.project && ws.schemaFocus.mode === 'preview') break
      const applied = ev.data.mode === 'applied'
      ws.setHighlight({ tables: ev.data.tables ?? [], columns: ev.data.columns ?? {} })
      ws.setSchemaFocus({
        mode: ev.data.mode, note: ev.data.note ?? '', reasons: ev.data.reasons ?? {},
        changes: applied ? [] : ev.data.changes ?? [], project: ev.data.project,
      })
      if (applied) void queryClient.invalidateQueries({ queryKey: ['schema', ws.activeDatasourceId] })
      ws.setWorkbenchTab('schema')
      break
    }
    case 'shell':
      if (ev.data.command) ws.enqueueTerminal({ command: ev.data.command, output: ev.data.output })
      break
  }
}
