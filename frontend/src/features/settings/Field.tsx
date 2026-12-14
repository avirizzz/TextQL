import { useId, type ReactNode } from 'react'
import { Label } from '@/components/ui/label'

interface Props {
  label: string
  hint?: ReactNode
  /** Receives the id to put on the control so the label is linked. */
  children: (id: string) => ReactNode
}

export function Field({ label, hint, children }: Props) {
  const id = useId()
  return (
    <div className="set-field">
      <Label htmlFor={id}>{label}</Label>
      {children(id)}
      {hint && <p className="set-hint">{hint}</p>}
    </div>
  )
}
