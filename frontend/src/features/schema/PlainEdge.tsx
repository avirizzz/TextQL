// Simple-view edge: smooth line with a small "belongs to" label instead of crow's-foot notation.
import { BaseEdge, EdgeLabelRenderer, getSmoothStepPath, type EdgeProps } from '@xyflow/react'
import type { CrowFlowEdge } from './schemaTypes'

export function PlainEdge(p: EdgeProps<CrowFlowEdge>) {
  const [path, lx, ly] = getSmoothStepPath({
    sourceX: p.sourceX, sourceY: p.sourceY, sourcePosition: p.sourcePosition,
    targetX: p.targetX, targetY: p.targetY, targetPosition: p.targetPosition, borderRadius: 16,
  })
  const emphasis = p.data?.emphasis ?? 'normal'
  return (
    <>
      <BaseEdge id={p.id} path={path} className="er-edge" data-emphasis={emphasis} markerEnd="url(#er-one-n)" />
      <EdgeLabelRenderer>
        <span className="sn-edge-label nodrag" data-emphasis={emphasis} style={{ transform: `translate(-50%, -50%) translate(${lx}px, ${ly}px)` }}>
          belongs to
        </span>
      </EdgeLabelRenderer>
    </>
  )
}
