// Table list -> React Flow nodes/edges with dagre auto-layout. Isolated tables are packed in a grid.
import { graphlib, layout } from '@dagrejs/dagre'
import type { TableSchema } from '@/lib/types'
import type { ChangeKind, CrowFlowEdge, Dir, TableFlowNode, View } from './schemaTypes'

export const NODE_W = 272
export const SIMPLE_W = 272

export const HEAD_H = 46
export const ROW_H = 26
export const MAX_COLS = 14

/** Simple card: title + description + one row per shown field (+ overflow line) + meta line. */
export function simpleHeight(t: TableSchema) {
  const fk = new Set(t.foreign_keys.map((f) => f.column))
  const n = t.columns.filter((c) => !c.primary_key && !fk.has(c.name)).length
  return 92 + Math.min(n, 6) * 24 + (n > 6 ? 20 : 0) + 22
}
export const nodeWidth = (view: View) => (view === 'simple' ? SIMPLE_W : NODE_W)
export const nodeHeight = (t: TableSchema, view: View = 'er') =>
  view === 'simple' ? simpleHeight(t) : HEAD_H + Math.min(t.columns.length, MAX_COLS) * ROW_H + (t.columns.length > MAX_COLS ? ROW_H : 0) + 8

export function buildEdges(tables: TableSchema[], view: View = 'er'): CrowFlowEdge[] {
  const names = new Set(tables.map((t) => t.name))
  const edges: CrowFlowEdge[] = []
  for (const t of tables) {
    for (const fk of t.foreign_keys) {
      if (!names.has(fk.ref_table)) continue
      const col = t.columns.find((c) => c.name === fk.column)
      edges.push({
        id: `${t.name}.${fk.column}->${fk.ref_table}.${fk.ref_column}`,
        type: view === 'simple' ? 'plain' : 'crow',
        source: t.name,
        target: fk.ref_table,
        ...(view === 'simple' ? {} : { sourceHandle: `${fk.column}-s`, targetHandle: `${fk.ref_column}-t` }),
        data: { optional: col?.nullable ?? true, emphasis: 'normal' },
      })
    }
  }
  return edges
}

/** Positions per table name. */
export function layoutTables(
  tables: TableSchema[], edges: CrowFlowEdge[], dir: Dir, view: View = 'er',
): Record<string, { x: number; y: number }> {
  const W = nodeWidth(view)
  const connected = new Set(edges.flatMap((e) => [e.source, e.target]))
  const g = new graphlib.Graph()
  g.setGraph({ rankdir: dir, nodesep: 36, ranksep: 110, marginx: 24, marginy: 24 })
  g.setDefaultEdgeLabel(() => ({}))
  for (const t of tables) if (connected.has(t.name)) g.setNode(t.name, { width: W, height: nodeHeight(t, view) })
  for (const e of edges) g.setEdge(e.source, e.target)
  layout(g)

  const pos: Record<string, { x: number; y: number }> = {}
  let maxY = 0
  let maxX = 0
  for (const t of tables) {
    if (!connected.has(t.name)) continue
    const n = g.node(t.name)
    pos[t.name] = { x: n.x - W / 2, y: n.y - nodeHeight(t, view) / 2 }
    maxY = Math.max(maxY, pos[t.name].y + nodeHeight(t, view))
    maxX = Math.max(maxX, pos[t.name].x + W)
  }
  const loose = tables.filter((t) => !connected.has(t.name))
  const perRow = dir === 'LR' ? Math.max(1, Math.min(4, Math.ceil(Math.sqrt(loose.length)))) : Math.max(2, Math.floor(maxX / (W + 36)) || 3)
  let x = 24
  let y = maxY ? maxY + 60 : 24
  let rowH = 0
  loose.forEach((t, i) => {
    if (i && i % perRow === 0) {
      x = 24
      y += rowH + 36
      rowH = 0
    }
    pos[t.name] = { x, y }
    x += W + 36
    rowH = Math.max(rowH, nodeHeight(t, view))
  })
  return pos
}

export function buildNodes(
  tables: TableSchema[], pos: Record<string, { x: number; y: number }>, dsId: string, dir: Dir, view: View = 'er',
  marks: { table: Record<string, ChangeKind>; col: Record<string, Record<string, ChangeKind>> } = { table: {}, col: {} },
): TableFlowNode[] {
  return tables.map((table) => ({
    id: table.name,
    type: (view === 'simple' ? 'simple' : 'table') as 'table',
    position: pos[table.name] ?? { x: 0, y: 0 },
    width: nodeWidth(view),
    height: nodeHeight(table, view),
    data: {
      table, dsId, emphasis: 'normal', hiCols: [], dir, change: marks.table[table.name],
      colChanges: marks.col[table.name] ?? {}, links: [...new Set(table.foreign_keys.map((f) => f.ref_table))],
    },
  }))
}
