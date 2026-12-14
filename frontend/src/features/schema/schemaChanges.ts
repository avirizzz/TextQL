// Overlay the agent's proposed schema changes on the real tables (ghost tables/columns + change marks).
import type { SchemaChange } from '@/lib/event-types'
import type { TableSchema } from '@/lib/types'
import type { ChangeKind } from './schemaTypes'

export interface Overlay {
  tables: TableSchema[]
  tableMarks: Record<string, ChangeKind>
  colMarks: Record<string, Record<string, ChangeKind>>
}

export const humanize = (name: string) => {
  const s = name.replace(/_/g, ' ').trim()
  return s.charAt(0).toUpperCase() + s.slice(1)
}

export function applyChanges(real: TableSchema[], changes: SchemaChange[]): Overlay {
  const tables = real.map((t) => ({ ...t, columns: [...t.columns], foreign_keys: [...t.foreign_keys] }))
  const byName = new Map(tables.map((t) => [t.name.toLowerCase(), t]))
  const tableMarks: Overlay['tableMarks'] = {}
  const colMarks: Overlay['colMarks'] = {}
  const mark = (t: string, kind: ChangeKind) => { if (tableMarks[t] !== 'removed') tableMarks[t] = kind }
  const markCol = (t: string, c: string, kind: ChangeKind) => { (colMarks[t] ??= {})[c] = kind }

  for (const ch of changes) {
    const t = byName.get(ch.table.toLowerCase())
    const name = t?.name ?? ch.table
    switch (ch.op) {
      case 'add_table': {
        if (t) break
        const ghost: TableSchema = {
          name: ch.table, description: 'New table (proposed)', row_count: null,
          columns: (ch.columns ?? []).map((c) => ({
            name: c.name, type: c.type || 'text', nullable: !c.primary_key, primary_key: !!c.primary_key, description: '', pii: false,
          })),
          foreign_keys: (ch.columns ?? []).filter((c) => c.ref).map((c) => {
            const [ref_table, ref_column = ''] = c.ref!.split('.')
            return { column: c.name, ref_table, ref_column }
          }),
        }
        tables.push(ghost)
        byName.set(ch.table.toLowerCase(), ghost)
        mark(ch.table, 'added')
        break
      }
      case 'drop_table': mark(name, 'removed'); break
      case 'rename_table': case 'add_index': mark(name, 'altered'); break
      case 'data': mark(name, 'data'); break
      case 'add_column':
        if (t && ch.column && !t.columns.some((c) => c.name === ch.column)) {
          t.columns.push({ name: ch.column, type: ch.type || 'text', nullable: true, primary_key: false, description: '', pii: false })
        }
        if (ch.column) markCol(name, ch.column, 'added')
        mark(name, 'altered')
        break
      case 'drop_column':
        if (ch.column) markCol(name, ch.column, 'removed')
        mark(name, 'altered')
        break
      case 'rename_column':
        if (ch.column) markCol(name, ch.column, 'altered')
        mark(name, 'altered')
        break
      default: break
    }
  }
  return { tables, tableMarks, colMarks }
}

export const CHANGE_LABEL: Record<ChangeKind, string> = {
  added: 'New', removed: 'Removed', altered: 'Changed', data: 'Rows change',
}
