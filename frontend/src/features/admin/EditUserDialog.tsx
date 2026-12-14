import { useState, type FormEvent } from 'react'
import { SpinnerGap } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from '@/components/ui/dialog'
import { Switch } from '@/components/ui/switch'
import type { AdminUser, Role } from '@/lib/types'
import { PasswordField } from './PasswordField'
import { passwordScore } from './passwordStrength'
import { RoleSelect } from './RoleSelect'
import { TablesPicker } from './TablesPicker'
import type { UserMutations } from './useAdmin'

interface Props {
  user: AdminUser
  isSelf: boolean
  tables: string[]
  tablesLoading: boolean
  mutations: UserMutations
  onClose: () => void
}

type Patch = Parameters<UserMutations['update']['mutate']>[0]['patch']

const same = (a: string[] | null, b: string[] | null) => JSON.stringify(a && [...a].sort()) === JSON.stringify(b && [...b].sort())

export function EditUserDialog({ user, isSelf, tables, tablesLoading, mutations, onClose }: Props) {
  const [role, setRole] = useState<Role>(user.role)
  const [disabled, setDisabled] = useState(user.disabled)
  const [allowed, setAllowed] = useState<string[] | null>(user.allowed_tables)
  const [password, setPassword] = useState('')
  const [confirming, setConfirming] = useState(false)
  const { update } = mutations

  const patch: Patch = {}
  const changes: string[] = []
  if (role !== user.role) { patch.role = role; changes.push(`role ${user.role} to ${role}`) }
  if (disabled !== user.disabled) { patch.disabled = disabled; changes.push(disabled ? 'disable the account' : 're-enable the account') }
  if (!same(allowed, user.allowed_tables)) { patch.allowed_tables = allowed; changes.push(allowed ? `restrict to ${allowed.length} tables` : 'allow all tables') }
  if (password) { patch.password = password; changes.push('reset the password') }
  const valid = (!password || passwordScore(password) > 0) && (allowed === null || allowed.length > 0)

  const apply = () => update.mutate({ id: user.id, patch }, { onSuccess: onClose })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (changes.length && valid) setConfirming(true)
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <form onSubmit={submit} className="adm-form">
          <DialogHeader>
            <DialogTitle>Edit {user.username}</DialogTitle>
            <DialogDescription>
              {isSelf ? 'You cannot change your own role or disable yourself.' : 'Changes apply on their next request.'}
            </DialogDescription>
          </DialogHeader>
          <RoleSelect value={role} onChange={setRole} disabled={isSelf} />
          <TablesPicker tables={tables} value={allowed} onChange={setAllowed} loading={tablesLoading} />
          <PasswordField label="New password" optional value={password} onChange={setPassword} />
          <label className="adm-switch">
            <span>
              <span className="block text-sm font-medium">Account disabled</span>
              <span className="text-xs text-muted-foreground">Disabled users cannot sign in.</span>
            </span>
            <Switch checked={disabled} onCheckedChange={setDisabled} disabled={isSelf} />
          </label>
          {confirming ? (
            <div className="adm-confirm" role="alert">
              <p className="text-sm">Confirm: {changes.join(', ')}.</p>
              <div className="flex gap-2">
                <Button type="button" variant="ghost" onClick={() => setConfirming(false)}>Back</Button>
                <Button type="button" onClick={apply} disabled={update.isPending}>
                  {update.isPending && <SpinnerGap className="animate-spin" />} Confirm
                </Button>
              </div>
            </div>
          ) : (
            <DialogFooter>
              <Button type="button" variant="ghost" onClick={onClose}>Cancel</Button>
              <Button type="submit" disabled={!changes.length || !valid}>Review changes</Button>
            </DialogFooter>
          )}
        </form>
      </DialogContent>
    </Dialog>
  )
}
