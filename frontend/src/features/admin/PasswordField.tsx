import { useId, useState } from 'react'
import { Eye, EyeSlash } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { MIN_PASSWORD, passwordScore, STRENGTH_LABELS } from './passwordStrength'

interface Props {
  value: string
  onChange: (v: string) => void
  label?: string
  optional?: boolean
}

export function PasswordField({ value, onChange, label = 'Password', optional }: Props) {
  const id = useId()
  const [show, setShow] = useState(false)
  const score = passwordScore(value)
  return (
    <div className="adm-field">
      <Label htmlFor={id}>{label}</Label>
      <div className="adm-pw">
        <Input id={id} type={show ? 'text' : 'password'} value={value} autoComplete="new-password"
          onChange={(e) => onChange(e.target.value)} aria-describedby={`${id}-meter`}
          aria-invalid={!!value && score === 0} />
        <Button type="button" variant="ghost" size="icon-sm" onClick={() => setShow(!show)}
          aria-label={show ? 'Hide password' : 'Show password'}>
          {show ? <EyeSlash /> : <Eye />}
        </Button>
      </div>
      <div id={`${id}-meter`} className="adm-meter" data-level={value ? score : -1} role="status">
        <span className="adm-bars" aria-hidden>{[1, 2, 3, 4].map((i) => <i key={i} data-on={score >= i} />)}</span>
        <span className="text-xs text-muted-foreground">
          {value ? STRENGTH_LABELS[score] : optional ? 'leave blank to keep the current password' : `at least ${MIN_PASSWORD} characters`}
        </span>
      </div>
    </div>
  )
}
