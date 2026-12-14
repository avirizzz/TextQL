import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'
import {
  ArrowsClockwise, ChatsCircle, Code, Cpu, Database, Lock, LockOpen, PlugsConnected, Table, TerminalWindow,
  TreeStructure,
} from '@phosphor-icons/react'
import { DatasourceSwitcher } from '@/components/layout/DatasourceSwitcher'
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState, Page, PageHeader } from '@/features/observability/Page'
import { api } from '@/lib/api'
import type { Datasource, TableSchema } from '@/lib/types'
import { useWorkspaceStore, type WorkbenchTab } from '@/stores/workspace'
import { WorkspaceTables } from './WorkspaceTables'
import './database.css'

const TOOLS = [
  { tab: 'sql', icon: Code, label: 'SQL Editor', detail: 'Write and run queries' },
  { tab: 'schema', icon: TreeStructure, label: 'ER Diagram', detail: 'Explore table links' },
  { tab: 'terminal', icon: TerminalWindow, label: 'SSH Terminal', detail: 'Open the database shell' },
  { tab: 'results', icon: Table, label: 'Results', detail: 'Inspect query output' },
] as const

function ActiveDatabase({ ds }: { ds: Datasource }) {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [replacement, setReplacement] = useState<string | null>(null)
  const schema = useWorkspaceStore((s) => s.schemaByDs[ds.id])
  const loading = useWorkspaceStore((s) => s.schemaLoading[ds.id])
  const check = useWorkspaceStore((s) => s.schemaChecks[ds.id])
  const health = useQuery({ queryKey: ['health'], queryFn: api.health, refetchInterval: 30_000 })
  const tables = schema?.tables ?? []
  const columns = tables.flatMap((table) => table.columns)
  const relationships = tables.reduce((sum, table) => sum + table.foreign_keys.length, 0)
  const status = loading ? 'Syncing schema' : check?.error ? 'Schema check failed' : schema ? 'Schema loaded' : 'Checking schema'
  const tone = loading ? 'warn' : check?.error ? 'bad' : schema ? 'ok' : 'warn'
  const agent = health.isError || health.data?.ok === false ? 'Status unavailable'
    : !health.data ? 'Checking status' : health.data.llm ? 'Online' : 'Manual mode'

  const openTool = (tab: WorkbenchTab, table?: TableSchema) => {
    const ws = useWorkspaceStore.getState()
    if (tab === 'schema') ws.setHighlight({ tables: table ? [table.name] : [], columns: {} })
    ws.setWorkbenchTab(tab)
    navigate('/#workbench')
  }

  const openQuery = (sql: string) => {
    useWorkspaceStore.getState().setEditorSql(sql)
    openTool('sql')
  }

  const queryTable = (table: TableSchema) => {
    const quote = ds.dialect === 'mysql' ? '`' : '"'
    const name = table.name.replaceAll(quote, quote + quote)
    const sql = `SELECT * FROM ${quote}${name}${quote} LIMIT 50;`
    const current = useWorkspaceStore.getState().editorSql.trim()
    if (current && current !== sql) setReplacement(sql)
    else openQuery(sql)
  }

  const refresh = async () => {
    const result = await useWorkspaceStore.getState().loadSchema(ds.id, true)
    if (result) void qc.invalidateQueries({ queryKey: ['sample', ds.id] })
  }

  return (
    <>
      <section className="dbw-hero" aria-label="Active database summary">
        <div className="dbw-hero-meta">
          <h2 className="dbw-title">{ds.name}</h2>
          <div className="dbw-title-row">
            <span className="chip mono">{ds.dialect}</span>
            <span className="chip" data-tone={ds.kind === 'sandbox' ? 'info' : undefined}>{ds.kind}</span>
            <span className="chip">
              {ds.readonly ? <Lock className="mr-1 size-3" /> : <LockOpen className="mr-1 size-3" />}
              {ds.readonly ? 'Read-only' : 'Writes require approval'}
            </span>
          </div>
          {ds.description && <p className="text-sm text-muted-foreground">{ds.description}</p>}
        </div>
        <Button variant="outline" onClick={() => void refresh()} disabled={loading}>
          <ArrowsClockwise className={loading ? 'motion-safe:animate-spin' : undefined} /> Refresh schema
        </Button>
      </section>

      <section className="dbw-conn-grid" aria-label="Database status">
        <div className="dbw-conn-card" role="status">
          <div className="dbw-conn-top"><span className="eyebrow">Schema</span><Database /></div>
          <span className="dbw-conn-val" data-tone={tone}>{status}</span>
          {check && !loading && !check.error && <span className="dbw-metric-note">Last fetch took {check.elapsedMs} ms</span>}
          {!loading && check?.error && <span className="dbw-metric-note">{schema ? 'Showing last loaded schema' : check.error}</span>}
        </div>
        <div className="dbw-conn-card">
          <div className="dbw-conn-top"><span className="eyebrow">Structure</span><TreeStructure /></div>
          <span className="dbw-conn-val">{schema ? `${tables.length} tables · ${columns.length} columns` : '—'}</span>
          {schema && <span className="dbw-metric-note">{relationships} foreign keys · {columns.filter((c) => c.pii).length} sensitive fields</span>}
        </div>
        <div className="dbw-conn-card">
          <div className="dbw-conn-top"><span className="eyebrow">SQL agent</span><Cpu /></div>
          <span className="dbw-conn-val">{agent}</span>
          {health.data?.ok && !health.isError && <span className="dbw-metric-note">
            {health.data.llm ? 'Ask in plain language' : 'Use the SQL editor to query directly'}
          </span>}
        </div>
      </section>

      <section aria-label="Workbench tools">
        <div className="section-head"><h3 className="section-title">Open in workbench</h3></div>
        <div className="dbw-tools">
          {TOOLS.map(({ tab, icon: Icon, label, detail }) => (
            <button key={tab} type="button" className="dbw-tool-btn" onClick={() => openTool(tab)}>
              <span className="dbw-tool-ico"><Icon className="size-4" /></span>
              <span><strong className="block text-sm">{label}</strong><span className="text-xs text-muted-foreground">{detail}</span></span>
            </button>
          ))}
        </div>
      </section>

      <WorkspaceTables
        ds={ds} tables={schema?.tables} loading={!!loading} error={!!check?.error}
        openQuery={queryTable} openDiagram={(table) => openTool('schema', table)}
      />
      <AlertDialog open={replacement !== null} onOpenChange={(open) => { if (!open) setReplacement(null) }}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Replace your SQL draft?</AlertDialogTitle>
            <AlertDialogDescription>The sample query will replace the current SQL in this database’s editor.</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep draft</AlertDialogCancel>
            <AlertDialogAction onClick={() => { if (replacement) openQuery(replacement) }}>Open sample query</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}

export function DatabaseWorkspacePage() {
  const ds = useWorkspaceStore((s) => s.datasources.find((d) => d.id === s.activeDatasourceId))
  const status = useWorkspaceStore((s) => s.datasourcesStatus)

  return (
    <Page label="Database Workspace">
      <PageHeader
        icon={Database} eyebrow="workspace" title="Database Workspace"
        description="Browse the schema and preview tables in your active database."
        actions={<div className="dbw-actions">
          <div className="dbw-switcher"><DatasourceSwitcher /></div>
          <Button asChild><Link to="/"><ChatsCircle /> Open Chat</Link></Button>
        </div>}
      />
      {ds ? <ActiveDatabase key={ds.id} ds={ds} />
        : status === 'loading' ? <Skeleton className="h-32 rounded-sm" />
        : status === 'error' ? (
          <EmptyState icon={PlugsConnected} title="Could not load databases">
            <Button variant="outline" size="sm" className="mt-2"
              onClick={() => void useWorkspaceStore.getState().loadDatasources().catch(() => undefined)}>Retry</Button>
          </EmptyState>
        ) : (
          <EmptyState icon={PlugsConnected} title="No database available">
            <p className="mb-3">Open Sandboxes to work with an isolated SQLite database.</p>
            <Button asChild size="sm"><Link to="/settings/sandboxes">Go to Sandboxes</Link></Button>
          </EmptyState>
        )}
    </Page>
  )
}
