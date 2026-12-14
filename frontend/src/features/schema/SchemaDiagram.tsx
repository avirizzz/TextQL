// ER diagram of the active datasource: dagre layout, crow's-foot edges, agent highlights.
import { useMemo, useRef, useState } from 'react'
import { ReactFlowProvider } from '@xyflow/react'
import { toPng } from 'html-to-image'
import { TreeStructure, Warning } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/http'
import { useWorkspaceStore } from '@/stores/workspace'
import { downloadDataUrl } from '../workbench/results/exporters'
import { FocusCard } from './FocusCard'
import { applyChanges } from './schemaChanges'
import { buildEdges, buildNodes, layoutTables } from './schemaLayout'
import type { Dir } from './schemaTypes'
import { SchemaFlow } from './SchemaFlow'
import { SchemaToolbar } from './SchemaToolbar'
import { useSchema } from './useSchema'
import './schema.css'

const SKIP = (n: HTMLElement) => !n.classList?.contains('er-toolbar') && !n.classList?.contains('react-flow__minimap') &&
  !n.classList?.contains('react-flow__controls')

export function SchemaDiagram() {
  const dsId = useWorkspaceStore((s) => s.activeDatasourceId)
  const q = useSchema(dsId)
  const [search, setSearch] = useState('')
  const [dir, setDir] = useState<Dir>('LR')
  const view = useWorkspaceStore((s) => s.schemaView)
  const setView = useWorkspaceStore((s) => s.setSchemaView)
  const changes = useWorkspaceStore((s) => s.schemaFocus?.changes)
  const project = useWorkspaceStore((s) => s.schemaFocus?.project)
  const ref = useRef<HTMLDivElement>(null)
  // a proposed new database is drawn on its own, not on top of the current one
  const overlay = useMemo(
    () => (q.data ? applyChanges(project ? [] : q.data.tables, changes ?? []) : null), [q.data, changes, project],
  )
  const all = overlay?.tables

  const tables = useMemo(() => {
    const term = search.trim().toLowerCase()
    if (!all || !term) return all ?? []
    return all.filter((t) => t.name.toLowerCase().includes(term) || t.columns.some((c) => c.name.toLowerCase().includes(term)))
  }, [all, search])

  const graph = useMemo(() => {
    const edges = buildEdges(tables, view)
    const marks = { table: overlay?.tableMarks ?? {}, col: overlay?.colMarks ?? {} }
    return { edges, nodes: buildNodes(tables, layoutTables(tables, edges, dir, view), dsId ?? '', dir, view, marks) }
  }, [tables, dir, dsId, view, overlay])

  const exportPng = () => {
    if (!ref.current) return
    const bg = getComputedStyle(document.documentElement).getPropertyValue('--background').trim() || '#fafafa'
    toPng(ref.current, { pixelRatio: 2, backgroundColor: bg, filter: SKIP })
      .then((url) => downloadDataUrl(`schema-${dsId}.png`, url))
      .catch(() => toast.error('Could not export diagram'))
  }

  if (!dsId) return <Notice icon={<TreeStructure />} title="No datasource selected" hint="Pick one from the switcher." />
  if (q.isPending) return <div className="er-loading"><Skeleton className="h-full w-full" /></div>
  if (q.isError) return <Notice icon={<Warning />} title="Could not load schema" hint={errorMessage(q.error)} />
  if (!all?.length) return <Notice icon={<TreeStructure />} title="No tables" hint="This datasource has no tables yet." />

  return (
    <div className="er-wrap" ref={ref}>
      <ReactFlowProvider>
        <SchemaToolbar
          search={search} onSearch={setSearch} view={view} onView={setView} dir={dir} onDir={setDir} shown={tables.length} total={all.length}
          edges={graph.edges.length} onExport={exportPng}
        />
        <FocusCard />
        {tables.length ? (
          <SchemaFlow key={`${dsId}|${dir}|${view}|${tables.map((t) => t.name).join(',')}|${(changes ?? []).map((c) => c.summary).join(';')}`} initial={graph.nodes} edges={graph.edges} dir={dir} />
        ) : (
          <Notice icon={<TreeStructure />} title="No match" hint={`Nothing matches "${search}".`} />
        )}
      </ReactFlowProvider>
    </div>
  )
}

function Notice({ icon, title, hint }: { icon: React.ReactNode; title: string; hint: string }) {
  return (
    <div className="rt-empty">
      <div className="rt-empty-ico">{icon}</div>
      <p>{title}</p>
      <span className="eyebrow">{hint}</span>
    </div>
  )
}
