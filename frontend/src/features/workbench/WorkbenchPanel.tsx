// Right-hand workbench: animated tab bar over SQL / Results / Chart / Schema / Terminal / Trace.
import { lazy, Suspense, useState, type KeyboardEvent, type ReactNode } from 'react'
import { motion } from 'motion/react'
import {
  ChartNoAxesCombined, Database, FileCode2, Network, ScrollText, SquareTerminal, Table2,
} from 'lucide-react'
import { TracePanel } from '@/features/chat/TracePanel'
import { cn } from '@/lib/utils'
import { useWorkspaceStore, type WorkbenchTab } from '@/stores/workspace'
import { ResultsPanel } from './results/ResultsPanel'
import { SqlTab } from './sql/SqlTab'
import './workbench.css'

const ChartPanel = lazy(() => import('./chart/ChartPanel').then((m) => ({ default: m.ChartPanel })))
const SchemaDiagram = lazy(() => import('../schema/SchemaDiagram').then((m) => ({ default: m.SchemaDiagram })))
const TerminalPanel = lazy(() => import('../terminal/TerminalPanel').then((m) => ({ default: m.TerminalPanel })))

const TABS: { id: WorkbenchTab; label: string; icon: ReactNode }[] = [
  { id: 'sql', label: 'SQL', icon: <FileCode2 /> },
  { id: 'results', label: 'Results', icon: <Table2 /> },
  { id: 'chart', label: 'Chart', icon: <ChartNoAxesCombined /> },
  { id: 'schema', label: 'Schema', icon: <Network /> },
  { id: 'terminal', label: 'Terminal', icon: <SquareTerminal /> },
  { id: 'trace', label: 'Trace', icon: <ScrollText /> },
]
/** Panels that keep their state (editor text, shell session) stay mounted once visited. */
const KEEP: WorkbenchTab[] = ['sql', 'terminal']

export function WorkbenchPanel() {
  const tab = useWorkspaceStore((s) => s.workbenchTab)
  const setTab = useWorkspaceStore((s) => s.setWorkbenchTab)
  const rows = useWorkspaceStore((s) => s.lastResult?.row_count)
  const hasError = useWorkspaceStore((s) => !!s.lastError)
  const ds = useWorkspaceStore((s) => s.datasources.find((d) => d.id === s.activeDatasourceId))
  const [visited, setVisited] = useState<Set<WorkbenchTab>>(() => new Set(['sql']))
  if (!visited.has(tab)) setVisited(new Set(visited).add(tab))

  const onKey = (e: KeyboardEvent) => {
    const i = TABS.findIndex((t) => t.id === tab)
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (d) setTab(TABS[(i + d + TABS.length) % TABS.length].id)
  }
  const show = (id: WorkbenchTab) => tab === id
  const mounted = (id: WorkbenchTab) => show(id) || (KEEP.includes(id) && visited.has(id))
  const fallback = <div className="wb-loading mono">loading…</div>

  return (
    <section className="wb panel" aria-label="Workbench">
      <header className="wb-tabs" role="tablist" aria-label="Workbench views" onKeyDown={onKey}>
        {TABS.map((t) => (
          <button
            key={t.id} role="tab" id={`wb-tab-${t.id}`} aria-selected={show(t.id)} aria-controls={`wb-pane-${t.id}`}
            tabIndex={show(t.id) ? 0 : -1} className="wb-tab" data-active={show(t.id) || undefined} onClick={() => setTab(t.id)}
          >
            {show(t.id) && <motion.span layoutId="wb-tab-pill" className="wb-tab-pill" transition={{ type: 'spring', stiffness: 520, damping: 38 }} />}
            <span className="wb-tab-label">
              {t.icon}{t.label}
              {t.id === 'results' && rows != null && <span className="wb-tab-count num">{rows}</span>}
              {t.id === 'results' && hasError && <span className="status-dot" data-status="error" />}
            </span>
          </button>
        ))}
        <span className="flex-1" />
        {ds && (
          <span className="wb-ds mono" title={ds.description || ds.name}>
            <Database />{ds.name}<em data-kind={ds.kind}>{ds.kind}</em>
          </span>
        )}
      </header>
      <div className="wb-body">
        {TABS.map((t) =>
          mounted(t.id) ? (
            <div
              key={t.id} role="tabpanel" id={`wb-pane-${t.id}`} aria-labelledby={`wb-tab-${t.id}`}
              className={cn('wb-pane', !show(t.id) && 'wb-pane-hidden')}
            >
              <Suspense fallback={fallback}>
                {t.id === 'sql' && <SqlTab />}
                {t.id === 'results' && <ResultsPanel />}
                {t.id === 'chart' && <ChartPanel />}
                {t.id === 'schema' && <SchemaDiagram />}
                {t.id === 'terminal' && <TerminalPanel />}
                {t.id === 'trace' && <TracePanel />}
              </Suspense>
            </div>
          ) : null,
        )}
      </div>
    </section>
  )
}
