import { KeyRound, Moon, Sun } from 'lucide-react'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import type { Permission } from '@/lib/types'
import { useSessionStore } from '@/stores/session'
import { useUiStore, type Theme } from '@/stores/ui'

const PERM_INFO: Record<Permission, string> = {
  ask: 'Chat with the agent',
  read: 'Run read-only queries',
  sandbox: 'Create sandboxes',
  write: 'Approve writes in sandboxes',
  upload: 'Upload files',
  terminal: 'Use the shell',
  users: 'Manage users',
  audit: 'View audit log',
  evals: 'Run evals',
}

export function ThemeCard() {
  const { theme, setTheme } = useUiStore()
  return (
    <section className="panel set-card" aria-labelledby="theme-title">
      <h2 id="theme-title" className="section-title">Appearance</h2>
      <ToggleGroup type="single" variant="outline" value={theme} aria-label="Theme"
        onValueChange={(v) => v && setTheme(v as Theme)}>
        <ToggleGroupItem value="dark" className="gap-1.5 px-3"><Moon /> Dark</ToggleGroupItem>
        <ToggleGroupItem value="light" className="gap-1.5 px-3"><Sun /> Light</ToggleGroupItem>
      </ToggleGroup>
      <p className="set-hint">Dark is the default. Saved in this browser only.</p>
    </section>
  )
}

export function SecurityCard() {
  const user = useSessionStore((s) => s.user)
  const permissions = useSessionStore((s) => s.permissions)
  if (!user) return null
  return (
    <section className="panel set-card" aria-labelledby="sec-title">
      <h2 id="sec-title" className="section-title flex items-center gap-2"><KeyRound className="size-4 text-primary" /> Session and access</h2>
      <dl className="set-dl">
        <div><dt>User</dt><dd className="mono">{user.username}</dd></div>
        <div><dt>Role</dt><dd><span className="chip" data-tone="info">{user.role}</span></dd></div>
        <div><dt>Tables</dt><dd className="mono">{user.allowed_tables ? user.allowed_tables.join(', ') || 'none' : 'all'}</dd></div>
      </dl>
      <div>
        <p className="eyebrow mb-2">Permissions</p>
        <ul className="flex flex-wrap gap-1.5">
          {permissions.map((p) => <li key={p} className="chip" title={PERM_INFO[p]}>{p}</li>)}
        </ul>
      </div>
      <p className="set-hint">
        Your session lives in an httpOnly, SameSite=Strict cookie; every change request carries a CSRF token.
        Writes only ever run inside sandboxes, after you approve them.
      </p>
    </section>
  )
}
