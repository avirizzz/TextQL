// Shared workbench state: datasources, schema cache, editor SQL, results, chart and highlights.
import { create } from 'zustand'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import type { SchemaChange } from '@/lib/event-types'
import type {
  ChartSpec, Datasource, QueryResult, SchemaResponse, WriteResult,
} from '@/lib/types'
import { useSessionStore } from './session'

// A shell command the agent ran ("ssh"), replayed in the terminal
export interface ShellReplay { command: string; output?: string }

export type SchemaView = 'er' | 'simple'
/** What the agent is pointing at on the diagram: an explanation plus any proposed schema changes. */
export interface SchemaFocus {
  mode: 'focus' | 'preview' | 'applied'
  note: string
  reasons: Record<string, string>
  changes: SchemaChange[]
  project?: boolean
}
/** table -> picked columns; an empty list means the whole table. */
export type Selection = Record<string, string[]>

export function selectionContext(sel: Selection): string {
  const parts = Object.entries(sel).map(([t, cols]) => (cols.length ? `${t} (${cols.join(', ')})` : `${t} (whole table)`))
  return parts.length ? `Regarding ${parts.join('; ')}: ` : ''
}

const VIEW_KEY = 'textql.schemaView'
const savedView = (): SchemaView => (localStorage.getItem(VIEW_KEY) === 'er' ? 'er' : 'simple')

export type WorkbenchTab = 'sql' | 'results' | 'chart' | 'schema' | 'terminal' | 'trace'
export interface Highlight {
  tables: string[]
  columns: Record<string, string[]>
}
const EMPTY_HIGHLIGHT: Highlight = { tables: [], columns: {} }
/** One entry of the result history shown as pills in the Results tab (newest first, max 10). */
export interface ResultEntry {
  id: number
  at: number
  sql: string
  result: QueryResult
}
const HISTORY_MAX = 10
let resultSeq = 0
let accountRevision = 0
const EMPTY_OUTPUTS = {
  lastResult: null, lastWrite: null, lastError: null, chartSpec: null, highlight: EMPTY_HIGHLIGHT, schemaFocus: null,
  resultHistory: [], activeResultId: null,
}
const DS_KEY = 'textql.activeDatasource'

function storedDs(): string | null {
  try {
    return localStorage.getItem(DS_KEY)
  } catch {
    return null
  }
}

interface WorkspaceState {
  datasources: Datasource[]
  datasourcesStatus: 'loading' | 'ready' | 'error'
  activeDatasourceId: string | null
  datasourceRevision: number
  editorDrafts: Record<string, string>
  schemaByDs: Record<string, SchemaResponse>
  schemaLoading: Record<string, boolean>
  schemaChecks: Record<string, { elapsedMs: number; error?: string }>
  activeThreadId: string | null
  editorSql: string
  lastResult: QueryResult | null
  lastWrite: WriteResult | null
  /** Last SQL error message (run/validate); used by "Fix with AI". */
  lastError: string | null
  resultHistory: ResultEntry[]
  activeResultId: number | null
  chartSpec: ChartSpec | null
  highlight: Highlight
  selection: Selection
  toggleTable: (t: string) => void
  toggleColumn: (t: string, c: string) => void
  clearSelection: () => void
  schemaView: SchemaView
  schemaFocus: SchemaFocus | null
  workbenchTab: WorkbenchTab
  /** Commands the agent wants the terminal to run; TerminalPanel drains it. */
  terminalQueue: ShellReplay[]

  loadDatasources: () => Promise<void>
  setActiveDatasource: (id: string | null, threadId?: string) => void
  loadSchema: (id: string, refresh?: boolean) => Promise<SchemaResponse | null>
  setActiveThread: (id: string | null) => void
  setEditorSql: (sql: string) => void
  /** Sets the shown result and records it in the history (sql defaults to the editor SQL). */
  setLastResult: (r: QueryResult | null, sql?: string) => void
  setLastWrite: (w: WriteResult | null) => void
  setLastError: (e: string | null) => void
  selectResult: (id: number) => void
  setChartSpec: (c: ChartSpec | null) => void
  setHighlight: (h: Highlight) => void
  setSchemaView: (v: SchemaView) => void
  setSchemaFocus: (f: SchemaFocus | null) => void
  clearHighlight: () => void
  setWorkbenchTab: (t: WorkbenchTab) => void
  enqueueTerminal: (item: ShellReplay) => void
  drainTerminal: () => ShellReplay[]
  resetOutputs: () => void
}

export const useWorkspaceStore = create<WorkspaceState>((set, get) => ({
  datasources: [],
  datasourcesStatus: 'loading',
  activeDatasourceId: storedDs(),
  datasourceRevision: 0,
  editorDrafts: {},
  schemaByDs: {},
  schemaLoading: {},
  schemaChecks: {},
  activeThreadId: null,
  editorSql: '',
  lastResult: null,
  lastWrite: null,
  lastError: null,
  resultHistory: [],
  activeResultId: null,
  chartSpec: null,
  highlight: EMPTY_HIGHLIGHT,
  workbenchTab: 'schema',
  schemaView: savedView(),
  schemaFocus: null,
  selection: {},
  terminalQueue: [],

  async loadDatasources() {
    const account = accountRevision
    set({ datasourcesStatus: 'loading' })
    try {
      const datasources = await api.datasources()
      if (account !== accountRevision) return
      const cur = get().activeDatasourceId
      const selected = datasources.some((d) => d.id === cur) ? cur : datasources[0]?.id ?? null
      get().setActiveDatasource(selected)
      set({ datasources, datasourcesStatus: 'ready' })
    } catch (e) {
      if (account !== accountRevision) return
      set({ datasourcesStatus: 'error' })
      throw e
    }
  },

  setActiveDatasource(id, threadId) {
    const previous = get().activeDatasourceId
    if (id !== previous) {
      try {
        if (id) localStorage.setItem(DS_KEY, id)
        else localStorage.removeItem(DS_KEY)
      } catch {
        /* ignore */
      }
      set((s) => ({
        ...EMPTY_OUTPUTS,
        activeDatasourceId: id,
        activeThreadId: threadId ?? null,
        datasourceRevision: s.datasourceRevision + 1,
        editorDrafts: previous ? { ...s.editorDrafts, [previous]: s.editorSql } : s.editorDrafts,
        editorSql: id ? s.editorDrafts[id] ?? '' : '',
        terminalQueue: [],
      }))
    } else if (threadId !== undefined) {
      set({ activeThreadId: threadId })
    }
    if (id && !get().schemaByDs[id] && !get().schemaChecks[id]) void get().loadSchema(id)
  },

  async loadSchema(id, refresh = false) {
    if (get().schemaLoading[id]) return null
    if (!refresh && get().schemaByDs[id]) return get().schemaByDs[id]
    const started = performance.now()
    const account = accountRevision
    const elapsed = () => Math.round(performance.now() - started)
    set((s) => ({ schemaLoading: { ...s.schemaLoading, [id]: true } }))
    try {
      const schema = await api.schema(id)
      if (account !== accountRevision) return null
      set((s) => ({
        schemaByDs: { ...s.schemaByDs, [id]: schema },
        schemaChecks: { ...s.schemaChecks, [id]: { elapsedMs: elapsed() } },
      }))
      return schema
    } catch (e) {
      if (account !== accountRevision) return null
      set((s) => ({
        schemaChecks: { ...s.schemaChecks, [id]: { elapsedMs: elapsed(), error: errorMessage(e) } },
      }))
      return null
    } finally {
      if (account === accountRevision) set((s) => ({ schemaLoading: { ...s.schemaLoading, [id]: false } }))
    }
  },

  setActiveThread: (activeThreadId) => set({ activeThreadId }),
  setEditorSql: (editorSql) => set({ editorSql }),
  setLastResult(lastResult, sql) {
    if (!lastResult) return set({ lastResult: null, activeResultId: null })
    const entry: ResultEntry = { id: ++resultSeq, at: Date.now(), sql: sql ?? get().editorSql, result: lastResult }
    set((s) => ({
      lastResult,
      lastError: null,
      activeResultId: entry.id,
      resultHistory: [entry, ...s.resultHistory].slice(0, HISTORY_MAX),
    }))
  },
  setLastWrite: (lastWrite) => set({ lastWrite }),
  setLastError: (lastError) => set({ lastError }),
  selectResult(id) {
    const e = get().resultHistory.find((h) => h.id === id)
    if (e) set({ lastResult: e.result, activeResultId: id })
  },
  setChartSpec: (chartSpec) => set({ chartSpec }),
  setHighlight: (highlight) => set({ highlight }),
  clearHighlight: () => set({ highlight: EMPTY_HIGHLIGHT, schemaFocus: null }),
  setSchemaView(schemaView) {
    localStorage.setItem(VIEW_KEY, schemaView)
    set({ schemaView })
  },
  setSchemaFocus: (schemaFocus) => set({ schemaFocus }),
  toggleTable(t) {
    const { [t]: was, ...rest } = get().selection
    const selection = was && was.length === 0 ? rest : { ...rest, [t]: [] }
    set({ selection, highlight: { tables: Object.keys(selection), columns: {} } })
  },
  toggleColumn(t, c) {
    const cols = get().selection[t] ?? []
    const next = cols.includes(c) ? cols.filter((x) => x !== c) : [...cols, c]
    const selection = { ...get().selection, [t]: next }
    if (!next.length && cols.includes(c)) delete selection[t]
    set({ selection, highlight: { tables: Object.keys(selection), columns: Object.fromEntries(Object.entries(selection).filter(([, v]) => v.length)) } })
  },
  clearSelection: () => set({ selection: {}, highlight: EMPTY_HIGHLIGHT }),
  setWorkbenchTab: (workbenchTab) => set({ workbenchTab }),
  enqueueTerminal: (item) => set((s) => ({ terminalQueue: [...s.terminalQueue, item], workbenchTab: 'terminal' })),
  drainTerminal() {
    const q = get().terminalQueue
    if (q.length) set({ terminalQueue: [] })
    return q
  },
  resetOutputs: () => set(EMPTY_OUTPUTS),
}))

useSessionStore.subscribe((state, previous) => {
  if (state.user?.id === previous.user?.id) return
  accountRevision += 1
  useWorkspaceStore.setState((s) => ({
    ...useWorkspaceStore.getInitialState(),
    activeDatasourceId: storedDs(),
    datasourceRevision: s.datasourceRevision + 1,
  }))
})
