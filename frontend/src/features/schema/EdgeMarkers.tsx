// Crow's-foot ER markers (many / one) in normal and highlighted colors, shared by all edges.
import { markerId } from './schemaTypes'

const COLORS = { n: 'var(--muted-foreground)', h: 'var(--brand-from)' }

function Marker({ id, refX, children, c }: { id: string; refX: number; children: React.ReactNode; c: string }) {
  return (
    <marker id={id} viewBox="0 0 22 20" markerWidth="22" markerHeight="20" refX={refX} refY="10" orient="auto" markerUnits="userSpaceOnUse">
      <g fill="none" stroke={c} strokeWidth="1.6" strokeLinecap="round">{children}</g>
    </marker>
  )
}

export function EdgeMarkers() {
  return (
    <svg className="er-markers" aria-hidden="true">
      <defs>
        {(['n', 'h'] as const).flatMap((k) => {
          const c = COLORS[k]
          const hi = k === 'h'
          return [
            // many (mandatory): crow's foot + bar. Entity is at x=0; path continues toward +x.
            <Marker key={`m${k}`} id={markerId('many', hi)} refX={0} c={c}>
              <path d="M13 10 L1 2 M13 10 L1 10 M13 10 L1 18 M16 3 V17" />
            </Marker>,
            // many (optional FK): crow's foot + circle
            <Marker key={`o${k}`} id={markerId('many-opt', hi)} refX={0} c={c}>
              <path d="M12 10 L1 2 M12 10 L1 10 M12 10 L1 18" />
              <circle cx="17" cy="10" r="3.2" fill="var(--card)" />
            </Marker>,
            // exactly one: double bar. Entity is at x=22 (end of path).
            <Marker key={`1${k}`} id={markerId('one', hi)} refX={22} c={c}>
              <path d="M17 3 V17 M11.5 3 V17" />
            </Marker>,
          ]
        })}
      </defs>
    </svg>
  )
}
