// Shared workbench state: datasources, schema cache, editor SQL, results, chart and highlights.
import { create } from 'zustand'
import { api } from '@/lib/api'
import type {
  ChartSpec, Datasource, QueryResult, SchemaResponse, WriteResult,
} from '@/lib/types'

// A shell command the agent ran ("ssh"), replayed in the terminal
export interface ShellReplay { command: string; output?: string }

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
  activeDatasourceId: string | null
  schemaByDs: Record<string, SchemaResponse>
  schemaLoading: Record<string, boolean>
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
  workbenchTab: WorkbenchTab
  /** Commands the agent wants the terminal to run; TerminalPanel drains it. */
  terminalQueue: ShellReplay[]

  loadDatasources: () => Promise<void>
  setActiveDatasource: (id: string | null) => void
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
  clearHighlight: () => void
  setWorkbenchTab: (t: WorkbenchTab) => void
  enqueueTerminal: (item: ShellReplay) => void
  drainTerminal: () => ShellReplay[]
  resetOutputs: () => void
}

export const useWorkspaceStore = create<WorkspaceState>((set, get) => ({
  datasources: [],
  activeDatasourceId: storedDs(),
  schemaByDs: {},
  schemaLoading: {},
  activeThreadId: null,
  editorSql: '',
  lastResult: null,
  lastWrite: null,
  lastError: null,
  resultHistory: [],
  activeResultId: null,
  chartSpec: null,
  highlight: EMPTY_HIGHLIGHT,
  workbenchTab: 'sql',
  terminalQueue: [],

  async loadDatasources() {
    const datasources = await api.datasources()
    const cur = get().activeDatasourceId
    const valid = datasources.some((d) => d.id === cur)
    set({ datasources })
    if (!valid) get().setActiveDatasource(datasources[0]?.id ?? null)
  },

  setActiveDatasource(id) {
    try {
      if (id) localStorage.setItem(DS_KEY, id)
    } catch {
      /* ignore */
    }
    set({ activeDatasourceId: id, highlight: EMPTY_HIGHLIGHT })
    if (id && !get().schemaByDs[id]) void get().loadSchema(id)
  },

  async loadSchema(id, refresh = false) {
    if (!refresh && get().schemaByDs[id]) return get().schemaByDs[id]
    set((s) => ({ schemaLoading: { ...s.schemaLoading, [id]: true } }))
    try {
      const schema = await api.schema(id)
      set((s) => ({ schemaByDs: { ...s.schemaByDs, [id]: schema } }))
      return schema
    } catch {
      return null
    } finally {
      set((s) => ({ schemaLoading: { ...s.schemaLoading, [id]: false } }))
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
  clearHighlight: () => set({ highlight: EMPTY_HIGHLIGHT }),
  setWorkbenchTab: (workbenchTab) => set({ workbenchTab }),
  enqueueTerminal: (item) => set((s) => ({ terminalQueue: [...s.terminalQueue, item], workbenchTab: 'terminal' })),
  drainTerminal() {
    const q = get().terminalQueue
    if (q.length) set({ terminalQueue: [] })
    return q
  },
  resetOutputs: () =>
    set({
      lastResult: null, lastWrite: null, lastError: null, chartSpec: null, highlight: EMPTY_HIGHLIGHT,
      resultHistory: [], activeResultId: null,
    }),
}))
