import { useState } from 'react'
import { Key, MagnifyingGlass, Table } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState } from '@/features/observability/Page'
import type { Datasource, TableSchema } from '@/lib/types'
import { TableInspector } from './TableInspector'

interface Props {
  ds: Datasource
  tables?: TableSchema[]
  loading: boolean
  error: boolean
  openQuery: (table: TableSchema) => void
  openDiagram: (table: TableSchema) => void
}

export function WorkspaceTables({ ds, tables, loading, error, openQuery, openDiagram }: Props) {
  const [search, setSearch] = useState('')
  const query = search.trim().toLowerCase()
  const filtered = tables?.filter((t) => t.name.toLowerCase().includes(query)
    || t.description.toLowerCase().includes(query) || t.columns.some((c) => c.name.toLowerCase().includes(query))) ?? []

  return (
    <section className="flex flex-col gap-3" aria-label="Tables">
      <div className="dbw-tables-head">
        <div>
          <h3 className="section-title">Tables in {ds.name}</h3>
          {tables && <span className="eyebrow" role="status">{filtered.length} of {tables.length} shown</span>}
        </div>
        {!!tables?.length && <div className="dbw-search">
          <MagnifyingGlass />
          <Input type="search" value={search} onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter tables or columns…" aria-label="Filter tables or columns" />
        </div>}
      </div>
      {!tables && loading ? (
        <div className="dbw-table-grid">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-36 rounded-sm" />)}</div>
      ) : !filtered.length ? (
        <EmptyState icon={Table} title={error && !tables ? 'Schema unavailable' : query && tables?.length ? 'No matching tables' : 'No tables available'}>
          {error && !tables ? 'Refresh the schema to try again.' : query && tables?.length
            ? <Button variant="ghost" size="sm" onClick={() => setSearch('')}>Clear search</Button>
            : 'Tables you can access will appear here.'}
        </EmptyState>
      ) : (
        <div className="dbw-table-grid">
          {filtered.map((table) => {
            const matches = query ? table.columns.filter((c) => c.name.toLowerCase().includes(query)) : []
            const preview = [...matches, ...table.columns.filter((c) => !matches.includes(c))].slice(0, 6)
            return (
              <article key={table.name} className="dbw-table-card">
                <div className="flex flex-col gap-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <h4 className="mono truncate text-sm font-semibold" title={table.name}>{table.name}</h4>
                    {table.row_count != null && <span className="chip num shrink-0">{table.row_count.toLocaleString()} rows</span>}
                  </div>
                  {table.description && <p className="line-clamp-2 text-xs text-muted-foreground">{table.description}</p>}
                  <div className="dbw-table-cols">
                    {preview.map((c) => (
                      <span key={c.name} className="dbw-col-tag" data-pk={c.primary_key} data-pii={c.pii}>
                        {c.primary_key && <Key className="size-2.5 shrink-0" />}
                        <span className="truncate" title={c.name}>{c.name}</span>
                      </span>
                    ))}
                    {table.columns.length > preview.length && <span className="dbw-col-tag">+{table.columns.length - preview.length}</span>}
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <TableInspector dsId={ds.id} table={table} openDiagram={() => openDiagram(table)} />
                  <Button size="sm" variant="ghost" aria-label={`Open sample query for ${table.name}`} onClick={() => openQuery(table)}>Query</Button>
                </div>
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
