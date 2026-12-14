import { useId } from 'react'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import type { Role } from '@/lib/types'

const ROLE_INFO: Record<Role, string> = {
  admin: 'Everything, plus users, audit log and evals',
  analyst: 'Ask, read, sandboxes, writes with approval, uploads, terminal',
  viewer: 'Ask and read only',
}

interface Props {
  value: Role
  onChange: (r: Role) => void
  disabled?: boolean
}

export function RoleSelect({ value, onChange, disabled }: Props) {
  const id = useId()
  return (
    <div className="adm-field">
      <Label htmlFor={id}>Role</Label>
      <Select value={value} onValueChange={(v) => onChange(v as Role)} disabled={disabled}>
        <SelectTrigger id={id} className="w-full"><SelectValue /></SelectTrigger>
        <SelectContent>
          {(Object.keys(ROLE_INFO) as Role[]).map((r) => <SelectItem key={r} value={r} className="capitalize">{r}</SelectItem>)}
        </SelectContent>
      </Select>
      <p className="text-xs text-muted-foreground">{ROLE_INFO[value]}</p>
    </div>
  )
}
