// Inline plan / validation findings shown between toolbar and editor.
import { AlertTriangle, ShieldAlert, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import type { PlanResult, ValidationResult } from '@/lib/types'

interface Props { plan: PlanResult | null; validation: ValidationResult | null; onClose: () => void }

export function PlanStrip({ plan, validation, onClose }: Props) {
  const issues = [...(validation?.errors ?? []), ...(validation?.warnings ?? [])]
  if (!plan && !issues.length) return null
  return (
    <div className="wb-strip" data-tone={validation && !validation.ok ? 'error' : 'info'}>
      <div className="wb-strip-body">
        {issues.map((m, i) => (
          <p key={i} className="wb-strip-line"><AlertTriangle />{m}</p>
        ))}
        {plan && (
          <>
            <div className="wb-strip-head">
              <span className="eyebrow">query plan</span>
              <span className="num wb-chip">~{plan.est_rows_scanned.toLocaleString()} rows scanned</span>
              {plan.requires_approval && <span className="wb-chip" data-tone="warn"><ShieldAlert />approval required</span>}
            </div>
            <ol className="wb-plan mono">
              {plan.steps.map((s, i) => <li key={i}>{s}</li>)}
            </ol>
            {plan.full_scans.length > 0 && (
              <p className="wb-strip-line" data-tone="warn">
                <AlertTriangle />Full scan on <b className="mono">{plan.full_scans.join(', ')}</b>
              </p>
            )}
          </>
        )}
      </div>
      <Button variant="ghost" size="icon-xs" onClick={onClose} aria-label="Dismiss"><X /></Button>
    </div>
  )
}
