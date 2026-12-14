import type { Edge, Node } from '@xyflow/react'
import type { TableSchema } from '@/lib/types'

export type Dir = 'LR' | 'TB'
export type Emphasis = 'normal' | 'glow' | 'dim'

export interface TableNodeData extends Record<string, unknown> {
  table: TableSchema
  dsId: string
  emphasis: Emphasis
  /** Columns accented by workspace.highlight. */
  hiCols: string[]
  dir: Dir
}
export type TableFlowNode = Node<TableNodeData, 'table'>

export interface CrowEdgeData extends Record<string, unknown> {
  optional: boolean
  emphasis: Emphasis
}
export type CrowFlowEdge = Edge<CrowEdgeData, 'crow'>

export const markerId = (kind: 'many' | 'many-opt' | 'one', hi: boolean) => `er-${kind}-${hi ? 'h' : 'n'}`
