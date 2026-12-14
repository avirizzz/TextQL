// Shows what the user picked on the diagram; the next question is about exactly these.
import { Table, X } from '@phosphor-icons/react'
import { humanize } from '@/features/schema/schemaChanges'
import { useWorkspaceStore } from '@/stores/workspace'

export function SelectionChips() {
  const sel = useWorkspaceStore((s) => s.selection)
  const toggleTable = useWorkspaceStore((s) => s.toggleTable)
  const toggleColumn = useWorkspaceStore((s) => s.toggleColumn)
  const clear = useWorkspaceStore((s) => s.clearSelection)
  const entries = Object.entries(sel)
  if (!entries.length) return null
  return (
    <div className="sel-chips" aria-label="Asking about">
      <span className="eyebrow">Asking about</span>
      {entries.map(([t, cols]) =>
        cols.length ? cols.map((c) => (
          <button key={`${t}.${c}`} type="button" className="sel-chip" onClick={() => toggleColumn(t, c)} title="Remove">
            {humanize(t)} › {humanize(c)} <X />
          </button>
        )) : (
          <button key={t} type="button" className="sel-chip" onClick={() => toggleTable(t)} title="Remove">
            <Table /> {humanize(t)} (whole table) <X />
          </button>
        ))}
      <button type="button" className="sel-clear" onClick={clear}>Clear</button>
    </div>
  )
}
