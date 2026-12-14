// Deterministic validation outcome for one attempt (ok badge, or the list of errors that triggered a retry).
import { CircleCheck, CircleX, TriangleAlert } from 'lucide-react'
import type { ValidationData } from '@/lib/types'

export function ValidationBadges({ v }: { v?: ValidationData }) {
  if (!v) return null
  return (
    <div className="valid" data-ok={v.ok}>
      <span className="valid-badge">
        {v.ok ? <CircleCheck className="size-3.5" /> : <CircleX className="size-3.5" />}
        {v.ok ? 'Validated' : 'Validation failed'}
      </span>
      {v.ok && v.warnings?.length ? (
        <span className="valid-badge valid-warn" title={v.warnings.join('\n')}>
          <TriangleAlert className="size-3.5" /> {v.warnings.length} warning{v.warnings.length > 1 ? 's' : ''}
        </span>
      ) : null}
      {!v.ok && v.errors?.length ? (
        <ul className="valid-errors">
          {v.errors.map((e, i) => <li key={i}>{e}</li>)}
        </ul>
      ) : null}
    </div>
  )
}
