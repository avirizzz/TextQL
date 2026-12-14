// Right-hand workbench: clear context bar + spacious tool tabs (SQL / Results / Charts / Schema / Terminal / Trace).
import { lazy, Suspense, useState, type KeyboardEvent, type ReactNode } from 'react'
import { Link } from 'react-router'
import { motion } from 'motion/react'
import {
  ArrowsInSimple, ArrowsOutSimple, ChartBar, Code, Database, Pulse, Table, TerminalWindow, TreeStructure,
} from '@phosphor-icons/react'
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
  { id: 'sql', label: 'SQL Editor', icon: <Code /> },
  { id: 'results', label: 'Results', icon: <Table /> },
  { id: 'chart', label: 'Charts', icon: <ChartBar /> },
  { id: 'schema', label: 'Schema', icon: <TreeStructure /> },
  { id: 'terminal', label: 'Terminal', icon: <TerminalWindow /> },
  { id: 'trace', label: 'Trace', icon: <Pulse /> },
]
/** Panels that keep their state (editor text, shell session) stay mounted once visited. */
const KEEP: WorkbenchTab[] = ['sql', 'terminal']

interface Props {
  expanded?: boolean
  onToggleExpand?: () => void
}

export function WorkbenchPanel({ expanded = false, onToggleExpand }: Props) {
  const tab = useWorkspaceStore((s) => s.workbenchTab)
  const setTab = useWorkspaceStore((s) => s.setWorkbenchTab)
  const rows = useWorkspaceStore((s) => s.lastResult?.row_count)
  const hasError = useWorkspaceStore((s) => !!s.lastError)
  const ds = useWorkspaceStore((s) => s.datasources.find((d) => d.id === s.activeDatasourceId))
  const datasourceRevision = useWorkspaceStore((s) => s.datasourceRevision)
  const schema = useWorkspaceStore((s) => (s.activeDatasourceId ? s.schemaByDs[s.activeDatasourceId] : undefined))
  const [visited, setVisited] = useState<Set<WorkbenchTab>>(() => new Set(['sql']))
  if (!visited.has(tab)) setVisited(new Set(visited).add(tab))

  const onKey = (e: KeyboardEvent) => {
    const i = TABS.findIndex((t) => t.id === tab)
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!d) return
    e.preventDefault()
    const next = TABS[(i + d + TABS.length) % TABS.length].id
    setTab(next)
    e.currentTarget.querySelector<HTMLButtonElement>(`#wb-tab-${next}`)?.focus()
  }
  const show = (id: WorkbenchTab) => tab === id
  const mounted = (id: WorkbenchTab) => show(id) || (KEEP.includes(id) && visited.has(id))
  const fallback = <div className="wb-loading mono">loading…</div>

  return (
    <section className="wb panel" aria-label="Workbench">
      <div className="wb-topbar">
        <Link to="/workspace" className="wb-ds mono" title="Open Database Workspace">
          <span className="status-dot" data-status={ds ? 'ok' : 'warn'} />
          <Database className="size-3.5 shrink-0 text-primary" />
          <span className="truncate font-medium text-foreground">{ds ? ds.name : 'No database'}</span>
          {ds && <em data-kind={ds.kind}>{ds.kind}</em>}
          {schema && <span className="text-[10px] text-muted-foreground">· {schema.tables.length} tables</span>}
        </Link>
        <span className="flex-1" />
        {onToggleExpand && (
          <button
            type="button" className="wb-expand" onClick={onToggleExpand}
            aria-label={expanded ? 'Restore split view' : 'Expand workbench'}
            title={expanded ? 'Restore split view' : 'Expand workbench'}
          >
            {expanded ? <ArrowsInSimple className="size-3.5" /> : <ArrowsOutSimple className="size-3.5" />}
            <span>{expanded ? 'Split view' : 'Expand'}</span>
          </button>
        )}
      </div>

      <header className="wb-tabs" role="tablist" aria-label="Workbench views" onKeyDown={onKey}>
        {TABS.map((t) => (
          <button
            key={t.id} role="tab" id={`wb-tab-${t.id}`} aria-selected={show(t.id)} aria-controls={`wb-pane-${t.id}`}
            tabIndex={show(t.id) ? 0 : -1} className="wb-tab" data-active={show(t.id) || undefined} onClick={() => setTab(t.id)}
          >
            {show(t.id) && <motion.span layoutId="wb-tab-pill" className="wb-tab-pill" transition={{ type: 'spring', stiffness: 520, damping: 38 }} />}
            <span className="wb-tab-label">
              {t.icon}
              <span>{t.label}</span>
              {t.id === 'results' && rows != null && <span className="wb-tab-count num">{rows}</span>}
              {t.id === 'results' && hasError && <span className="status-dot" data-status="error" />}
            </span>
          </button>
        ))}
      </header>

      <div className="wb-body">
        {TABS.map((t) =>
          mounted(t.id) ? (
            <div
              key={t.id} role="tabpanel" id={`wb-pane-${t.id}`} aria-labelledby={`wb-tab-${t.id}`}
              className={cn('wb-pane', !show(t.id) && 'wb-pane-hidden')}
            >
              <Suspense fallback={fallback}>
                {t.id === 'sql' && <SqlTab key={datasourceRevision} />}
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
