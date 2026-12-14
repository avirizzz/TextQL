import type { Edge, Node } from '@xyflow/react'
import type { TableSchema } from '@/lib/types'

export type Dir = 'LR' | 'TB'
export type Emphasis = 'normal' | 'glow' | 'dim'
export type ChangeKind = 'added' | 'removed' | 'altered' | 'data'
export type View = 'simple' | 'er'

export interface TableNodeData extends Record<string, unknown> {
  table: TableSchema
  dsId: string
  emphasis: Emphasis
  /** Columns accented by workspace.highlight. */
  hiCols: string[]
  dir: Dir
  /** Proposed change on the whole table, and per column. */
  change?: ChangeKind
  colChanges: Record<string, ChangeKind>
  /** Tables this one points to (for the simple view). */
  links: string[]
}
export type TableFlowNode = Node<TableNodeData, 'table'>

export interface CrowEdgeData extends Record<string, unknown> {
  optional: boolean
  emphasis: Emphasis
}
export type CrowFlowEdge = Edge<CrowEdgeData, 'crow' | 'plain'>

export const markerId = (kind: 'many' | 'many-opt' | 'one', hi: boolean) => `er-${kind}-${hi ? 'h' : 'n'}`
