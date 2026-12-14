import { useState, type FormEvent } from 'react'
import { SpinnerGap } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import type { Role } from '@/lib/types'
import { PasswordField } from './PasswordField'
import { passwordScore, USERNAME_RE } from './passwordStrength'
import { RoleSelect } from './RoleSelect'
import { TablesPicker } from './TablesPicker'
import type { UserMutations } from './useAdmin'

interface Props {
  tables: string[]
  tablesLoading: boolean
  mutations: UserMutations
  onClose: () => void
}

export function CreateUserDialog({ tables, tablesLoading, mutations, onClose }: Props) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<Role>('analyst')
  const [allowed, setAllowed] = useState<string[] | null>(null)
  const { create } = mutations
  const nameOk = USERNAME_RE.test(username)
  const valid = nameOk && passwordScore(password) > 0 && (allowed === null || allowed.length > 0)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (valid) create.mutate({ username, password, role, allowed_tables: allowed }, { onSuccess: onClose })
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <form onSubmit={submit} className="adm-form">
          <DialogHeader>
            <DialogTitle>Create user</DialogTitle>
            <DialogDescription>Accounts are created active. Share the password through a secure channel.</DialogDescription>
          </DialogHeader>
          <div className="adm-field">
            <Label htmlFor="adm-username">Username</Label>
            <Input id="adm-username" autoFocus autoComplete="off" value={username} maxLength={32}
              onChange={(e) => setUsername(e.target.value)} aria-invalid={!!username && !nameOk} />
            <p className="text-xs text-muted-foreground">3-32 characters: letters, numbers, dot, dash, underscore.</p>
          </div>
          <PasswordField value={password} onChange={setPassword} />
          <RoleSelect value={role} onChange={setRole} />
          <TablesPicker tables={tables} value={allowed} onChange={setAllowed} loading={tablesLoading} />
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={onClose}>Cancel</Button>
            <Button type="submit" disabled={!valid || create.isPending}>
              {create.isPending && <SpinnerGap className="animate-spin" />} Create user
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
