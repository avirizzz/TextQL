import { useState } from 'react'
import { Key, TreeStructure } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { SampleRows } from '@/features/schema/SampleRows'
import type { TableSchema } from '@/lib/types'

interface Props {
  dsId: string
  table: TableSchema
  openDiagram: () => void
}

export function TableInspector({ dsId, table, openDiagram }: Props) {
  const [showRows, setShowRows] = useState(false)

  return (
    <Sheet onOpenChange={(open) => { if (!open) setShowRows(false) }}>
      <SheetTrigger asChild>
        <Button size="sm" variant="outline" aria-label={`Inspect ${table.name}`}>Inspect</Button>
      </SheetTrigger>
      <SheetContent className="dbw-inspector">
        <SheetHeader className="pr-14">
          <SheetTitle className="mono break-all text-lg">{table.name}</SheetTitle>
          <SheetDescription>{table.description || `${table.columns.length} columns · ${table.foreign_keys.length} foreign keys`}</SheetDescription>
        </SheetHeader>
        <div className="dbw-inspector-body">
          <section className="dbw-inspector-section" aria-label="Columns">
            <h3 className="section-title">Columns</h3>
            <ul className="dbw-column-list">
              {table.columns.map((c) => (
                <li key={c.name}>
                  <div className="dbw-column-top">
                    <strong className="mono break-all text-sm">{c.name}</strong>
                    <span className="dbw-col-tag">{c.type}</span>
                    {c.primary_key && <span className="dbw-col-tag" data-pk="true"><Key className="size-3" /> Primary key</span>}
                    {c.pii && <span className="dbw-col-tag" data-pii="true">Sensitive</span>}
                    {c.nullable && <span className="dbw-col-tag">Nullable</span>}
                  </div>
                  {c.description && <p className="text-xs text-muted-foreground">{c.description}</p>}
                </li>
              ))}
            </ul>
          </section>
          <section className="dbw-inspector-section" aria-label="Foreign key relationships">
            <div className="dbw-tables-head">
              <h3 className="section-title">Foreign keys</h3>
              <Button size="sm" variant="ghost" onClick={openDiagram}><TreeStructure /> Open diagram</Button>
            </div>
            {table.foreign_keys.length ? <ul className="dbw-column-list">
              {table.foreign_keys.map((fk, i) => (
                <li className="mono break-all text-xs" key={i}>{fk.column} → {fk.ref_table}.{fk.ref_column}</li>
              ))}
            </ul> : <p className="text-xs text-muted-foreground">No foreign keys on this table.</p>}
          </section>
          <section className="dbw-inspector-section" aria-label="Sample rows">
            <div className="dbw-tables-head">
              <h3 className="section-title">Sample rows</h3>
              <Button size="sm" variant="outline" aria-expanded={showRows} onClick={() => setShowRows(!showRows)}>
                {showRows ? 'Hide sample' : 'Preview rows'}
              </Button>
            </div>
            {showRows && <SampleRows dsId={dsId} table={table.name} limit={10} />}
          </section>
        </div>
      </SheetContent>
    </Sheet>
  )
}
