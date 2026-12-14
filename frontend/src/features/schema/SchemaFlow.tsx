// The React Flow canvas: nodes carry highlight emphasis from workspace.highlight, edges follow.
import { useEffect, useMemo } from 'react'
import {
  Background, BackgroundVariant, Controls, MiniMap, ReactFlow, useNodesState, useReactFlow,
} from '@xyflow/react'
import { useWorkspaceStore } from '@/stores/workspace'
import { CrowEdge } from './CrowEdge'
import { PlainEdge } from './PlainEdge'
import { SimpleNode } from './SimpleNode'
import { EdgeMarkers } from './EdgeMarkers'
import type { CrowFlowEdge, Dir, Emphasis, TableFlowNode } from './schemaTypes'
import { TableNode } from './TableNode'
import '@xyflow/react/dist/style.css'

const nodeTypes = { table: TableNode, simple: SimpleNode }
const edgeTypes = { crow: CrowEdge, plain: PlainEdge }

interface Props { initial: TableFlowNode[]; edges: CrowFlowEdge[]; dir: Dir }

export function SchemaFlow({ initial, edges, dir }: Props) {
  const hl = useWorkspaceStore((s) => s.highlight)
  const picking = useWorkspaceStore((s) => Object.keys(s.selection).length > 0)
  const [nodes, , onNodesChange] = useNodesState(initial)
  const { fitView } = useReactFlow()

  const lit = useMemo(() => new Set([...hl.tables, ...Object.keys(hl.columns)]), [hl])
  const active = lit.size > 0
  const emph = (id: string): Emphasis => (!active ? 'normal' : lit.has(id) ? 'glow' : 'dim')

  const shownNodes = useMemo(
    () => nodes.map((n) => ({ ...n, data: { ...n.data, dir, emphasis: emph(n.id), hiCols: hl.columns[n.id] ?? [] } })),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [nodes, hl, lit, dir],
  )
  const shownEdges = useMemo(
    () =>
      edges.map((e) => ({
        ...e,
        type: e.type,
        data: {
          optional: e.data?.optional ?? true,
          emphasis: (!active ? 'normal' : lit.has(e.source) && lit.has(e.target) ? 'glow' : 'dim') as Emphasis,
        },
      })),
    [edges, lit, active],
  )

  // Bring highlighted tables into view when the agent points at them.
  useEffect(() => {
    if (!hl.tables.length || picking) return  // never move the canvas under the user's cursor while they pick
    void fitView({ nodes: hl.tables.map((id) => ({ id })), padding: 0.4, duration: 450, maxZoom: 1.1 })
  }, [hl.tables, picking, fitView])

  return (
    <ReactFlow
      nodes={shownNodes} edges={shownEdges} nodeTypes={nodeTypes} edgeTypes={edgeTypes}
      onNodesChange={onNodesChange} fitView fitViewOptions={{ padding: 0.18, maxZoom: 1 }}
      minZoom={0.1} maxZoom={1.8} nodesConnectable={false} elementsSelectable
      proOptions={{ hideAttribution: true }} className="er-flow"
    >
      <Background variant={BackgroundVariant.Dots} gap={22} size={1.2} />
      <Controls showInteractive={false} position="bottom-left" />
      <MiniMap
        pannable zoomable position="bottom-right" maskColor="rgb(0 0 0 / 35%)"
        nodeStrokeWidth={0} nodeBorderRadius={3}
        nodeColor={(n) => ((n.data as { emphasis?: Emphasis }).emphasis === 'glow' ? '#ef233c' : '#71717a')}
      />
      <EdgeMarkers />
    </ReactFlow>
  )
}
