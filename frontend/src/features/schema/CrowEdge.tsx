// Bezier edge between FK and referenced column with crow's-foot (child) and double-bar (parent) ends.
import { BaseEdge, getBezierPath, type EdgeProps } from '@xyflow/react'
import { markerId, type CrowFlowEdge } from './schemaTypes'

export function CrowEdge(p: EdgeProps<CrowFlowEdge>) {
  const [path] = getBezierPath({
    sourceX: p.sourceX, sourceY: p.sourceY, sourcePosition: p.sourcePosition,
    targetX: p.targetX, targetY: p.targetY, targetPosition: p.targetPosition, curvature: 0.35,
  })
  const emphasis = p.data?.emphasis ?? 'normal'
  const hi = emphasis === 'glow'
  return (
    <BaseEdge
      id={p.id} path={path} className="er-edge" data-emphasis={emphasis}
      markerStart={`url(#${markerId(p.data?.optional ? 'many-opt' : 'many', hi)})`}
      markerEnd={`url(#${markerId('one', hi)})`}
    />
  )
}
