import { useEffect, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router'
import {
  ArrowsClockwise, ChatsCircle, Code, Cpu, Database, Key, Lock, LockOpen, MagnifyingGlass,
  PlugsConnected, ShieldWarning, Table, TerminalWindow, TreeStructure, WifiHigh, WifiSlash,
} from '@phosphor-icons/react'
import { DatasourceSwitcher } from '@/components/layout/DatasourceSwitcher'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState, Page, PageHeader } from '@/features/observability/Page'
import { api } from '@/lib/api'
import type { TableSchema } from '@/lib/types'
import { useWorkspaceStore, type WorkbenchTab } from '@/stores/workspace'
import './database.css'

export function DatabaseWorkspacePage() {
  const navigate = useNavigate()
  const {
    datasources, activeDatasourceId, schemaByDs, schemaLoading, loadSchema, setEditorSql, setWorkbenchTab, setHighlight,
  } = useWorkspaceStore()
  const ds = datasources.find((d) => d.id === activeDatasourceId) ?? null
  const schema = ds ? schemaByDs[ds.id] : undefined
  const loadingSchema = ds ? !!schemaLoading[ds.id] : false
  const [pingMs, setPingMs] = useState<number | null>(null)
  const [search, setSearch] = useState('')

  const health = useQuery({ queryKey: ['health'], queryFn: api.health, refetchInterval: 30_000 })

  useEffect(() => {
    if (ds && !schemaByDs[ds.id] && !schemaLoading[ds.id]) {
      const t0 = performance.now()
      void loadSchema(ds.id).then((res) => {
        if (res) setPingMs(Math.max(1, Math.round(performance.now() - t0)))
      })
    }
  }, [ds, schemaByDs, schemaLoading, loadSchema])

  const testConnection = async () => {
    if (!ds) return
    const t0 = performance.now()
    await Promise.all([health.refetch(), loadSchema(ds.id, true)])
    setPingMs(Math.max(1, Math.round(performance.now() - t0)))
  }

  const stats = useMemo(() => {
    const tables = schema?.tables ?? []
    const cols = tables.reduce((s, t) => s + t.columns.length, 0)
    const fks = tables.reduce((s, t) => s + t.foreign_keys.length, 0)
    const pii = tables.reduce((s, t) => s + t.columns.filter((c) => c.pii).length, 0)
    const rows = tables.reduce((s, t) => s + (t.row_count ?? 0), 0)
    return { tables: tables.length, cols, fks, pii, rows }
  }, [schema])

  const filteredTables = useMemo(() => {
    const list = schema?.tables ?? []
    const q = search.trim().toLowerCase()
    if (!q) return list
    return list.filter((t) => t.name.toLowerCase().includes(q) || t.columns.some((c) => c.name.toLowerCase().includes(q)))
  }, [schema, search])

  const openTool = (tab: WorkbenchTab, table?: TableSchema) => {
    if (table) {
      if (tab === 'sql') setEditorSql(`SELECT * FROM ${table.name} LIMIT 50;`)
      if (tab === 'schema') setHighlight({ tables: [table.name], columns: {} })
    }
    setWorkbenchTab(tab)
    navigate('/')
  }

  const apiUp = !health.isError && health.data?.ok !== false
  const connected = apiUp && !!ds && !!schema
  const connLabel = !ds ? 'No database' : !apiUp ? 'Disconnected' : loadingSchema ? 'Syncing…' : schema ? 'Connected' : 'Degraded'
  const connTone = !ds || !apiUp ? 'error' : schema ? 'ok' : 'warn'

  return (
    <Page label="Database Workspace">
      <PageHeader
        icon={Database}
        eyebrow="workspace"
        title="Database Workspace"
        description="Inspect your active datasource, live connection diagnostics, and schema structure."
        actions={
          <div className="flex flex-wrap items-end gap-2">
            <div className="w-56"><DatasourceSwitcher /></div>
            <Button variant="outline" onClick={() => void testConnection()} disabled={!ds || loadingSchema}>
              <ArrowsClockwise className={loadingSchema ? 'animate-spin' : undefined} /> Test connection
            </Button>
            <Button onClick={() => navigate('/')}>
              <ChatsCircle /> Open Chat
            </Button>
          </div>
        }
      />

      {!ds ? (
        <EmptyState icon={PlugsConnected} title="No database connected">
          <p className="mb-3">Select a datasource above or create an isolated SQLite sandbox to start querying.</p>
          <Button size="sm" onClick={() => navigate('/settings/sandboxes')}>Go to Sandboxes</Button>
        </EmptyState>
      ) : (
        <>
          <section className="dbw-hero" aria-label="Active database summary">
            <div className="dbw-hero-meta">
              <div className="dbw-title-row">
                <h2 className="dbw-title">{ds.name}</h2>
                <span className="chip" data-tone={connTone === 'ok' ? 'ok' : connTone === 'error' ? 'bad' : 'warn'}>
                  <span className="status-dot mr-1.5" data-status={connTone} data-pulse={connected} />
                  {connLabel}
                </span>
                <span className="chip mono">{ds.dialect}</span>
                <span className="chip" data-tone={ds.kind === 'sandbox' ? 'info' : undefined}>
                  {ds.readonly ? <Lock className="mr-1 size-3" /> : <LockOpen className="mr-1 size-3" />}
                  {ds.kind === 'sandbox' ? 'sandbox · writable' : `${ds.kind} · read-only`}
                </span>
              </div>
              <p className="text-sm text-muted-foreground">
                {ds.description || `Connected ${ds.dialect} datasource (${ds.id}).`}
              </p>
            </div>
            {schema?.fingerprint && (
              <div className="text-right">
                <span className="eyebrow block">Schema fingerprint</span>
                <span className="mono text-xs text-muted-foreground">{schema.fingerprint.slice(0, 14)}</span>
              </div>
            )}
          </section>

          <section className="dbw-conn-grid" aria-label="Connection health">
            <div className="dbw-conn-card">
              <div className="dbw-conn-top">
                <span className="eyebrow">Database Link</span>
                {apiUp ? <WifiHigh className="size-4 text-success" /> : <WifiSlash className="size-4 text-destructive" />}
              </div>
              <span className="dbw-conn-val">{apiUp ? (schema ? 'Healthy & synced' : 'API reachable') : 'Backend offline'}</span>
              <span className="mono text-[11px] text-muted-foreground">
                {pingMs != null ? `Round-trip ${pingMs} ms` : 'Click Test connection to ping'}
              </span>
            </div>
            <div className="dbw-conn-card">
              <div className="dbw-conn-top">
                <span className="eyebrow">SQL Agent (LLM)</span>
                <Cpu className="size-4 text-primary" />
              </div>
              <span className="dbw-conn-val">{health.data?.llm ? 'Online' : 'Manual mode'}</span>
              <span className="mono text-[11px] text-muted-foreground">
                {health.data?.llm ? 'Natural-language SQL ready' : 'Direct SQL & terminal active'}
              </span>
            </div>
            <div className="dbw-conn-card">
              <div className="dbw-conn-top">
                <span className="eyebrow">Schema Index</span>
                <TreeStructure className="size-4 text-foreground" />
              </div>
              <span className="dbw-conn-val">{health.data?.index ? 'Indexed' : 'Live introspection'}</span>
              <span className="mono text-[11px] text-muted-foreground">
                {stats.tables} tables · {stats.fks} foreign keys
              </span>
            </div>
            <div className="dbw-conn-card">
              <div className="dbw-conn-top">
                <span className="eyebrow">Volume &amp; Governance</span>
                <ShieldWarning className="size-4 text-warning" />
              </div>
              <span className="dbw-conn-val num">{stats.rows.toLocaleString()} rows</span>
              <span className="mono text-[11px] text-muted-foreground">
                {stats.cols} columns · {stats.pii} PII tagged
              </span>
            </div>
          </section>

          <section aria-label="Quick workspace tools">
            <div className="section-head">
              <h3 className="section-title">Open in workbench</h3>
              <span className="eyebrow">direct access</span>
            </div>
            <div className="dbw-tools">
              <button type="button" className="dbw-tool-btn" onClick={() => openTool('sql')}>
                <span className="dbw-tool-ico"><Code className="size-4" /></span>
                <span><strong className="block text-sm">SQL Editor</strong><span className="text-xs text-muted-foreground">Write &amp; run queries</span></span>
              </button>
              <button type="button" className="dbw-tool-btn" onClick={() => openTool('schema')}>
                <span className="dbw-tool-ico"><TreeStructure className="size-4" /></span>
                <span><strong className="block text-sm">ER Diagram</strong><span className="text-xs text-muted-foreground">Explore table links</span></span>
              </button>
              <button type="button" className="dbw-tool-btn" onClick={() => openTool('terminal')}>
                <span className="dbw-tool-ico"><TerminalWindow className="size-4" /></span>
                <span><strong className="block text-sm">SSH Terminal</strong><span className="text-xs text-muted-foreground">Shell into database</span></span>
              </button>
              <button type="button" className="dbw-tool-btn" onClick={() => openTool('chart')}>
                <span className="dbw-tool-ico"><Table className="size-4" /></span>
                <span><strong className="block text-sm">Charts &amp; Results</strong><span className="text-xs text-muted-foreground">Inspect query output</span></span>
              </button>
            </div>
          </section>

          <section className="flex flex-col gap-3" aria-label="Tables">
            <div className="dbw-tables-head">
              <div>
                <h3 className="section-title">Tables in {ds.name}</h3>
                <span className="eyebrow">{filteredTables.length} of {stats.tables} shown</span>
              </div>
              <div className="dbw-search">
                <MagnifyingGlass />
                <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Filter tables or columns…" aria-label="Filter tables" />
              </div>
            </div>

            {loadingSchema && !schema ? (
              <div className="dbw-table-grid">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-36 rounded-sm" />)}</div>
            ) : (
              <div className="dbw-table-grid">
                {filteredTables.map((t) => (
                  <article key={t.name} className="dbw-table-card">
                    <div className="flex flex-col gap-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="mono truncate text-sm font-semibold">{t.name}</span>
                        {t.row_count != null && <span className="chip num">{t.row_count.toLocaleString()} rows</span>}
                      </div>
                      {t.description && <p className="line-clamp-2 text-xs text-muted-foreground">{t.description}</p>}
                      <div className="dbw-table-cols pt-1">
                        {t.columns.slice(0, 6).map((c) => (
                          <span key={c.name} className="dbw-col-tag" data-pk={c.primary_key} data-pii={c.pii}>
                            {c.primary_key && <Key className="size-2.5" />}
                            {c.name}
                          </span>
                        ))}
                        {t.columns.length > 6 && <span className="dbw-col-tag">+{t.columns.length - 6}</span>}
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5 pt-1">
                      <Button size="xs" variant="outline" onClick={() => openTool('sql', t)}>Query</Button>
                      <Button size="xs" variant="ghost" onClick={() => openTool('schema', t)}>Schema</Button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </Page>
  )
}
