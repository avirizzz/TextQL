import { useId } from 'react'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { NAME_HINT, nameError } from './sandboxMeta'

interface Props {
  value: string
  onChange: (v: string) => void
  autoFocus?: boolean
}

/** Sandbox name input with live validation; the error shows only after the first edit. */
export function NameField({ value, onChange, autoFocus }: Props) {
  const id = useId()
  const err = value ? nameError(value) : null
  return (
    <div className="sbx-field">
      <Label htmlFor={id}>Name</Label>
      <Input
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        maxLength={40}
        autoFocus={autoFocus}
        placeholder="Q3 pricing experiment"
        aria-invalid={!!err}
        aria-describedby={`${id}-hint`}
      />
      <p id={`${id}-hint`} className="sbx-hint" data-error={!!err}>{NAME_HINT}</p>
    </div>
  )
}
