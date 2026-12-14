import { useState } from 'react'
import { ShieldCheck, UserPlus } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Page, PageHeader, Reveal } from '@/features/observability/Page'
import type { AdminUser } from '@/lib/types'
import { useSessionStore } from '@/stores/session'
import { CreateUserDialog } from './CreateUserDialog'
import { EditUserDialog } from './EditUserDialog'
import { useUserMutations, usePrimaryTables, useUsers } from './useAdmin'
import { UsersTable } from './UsersTable'
import './admin.css'

export function AdminPage() {
  const selfId = useSessionStore((s) => s.user?.id)
  const users = useUsers()
  const { tables, loading } = usePrimaryTables()
  const mutations = useUserMutations()
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<AdminUser | null>(null)

  return (
    <Page label="Admin">
      <PageHeader
        icon={ShieldCheck}
        eyebrow="access control"
        title="Admin"
        description="Create users, assign roles and restrict which tables each person can query. Every change lands in the audit log."
        actions={<Button onClick={() => setCreating(true)}><UserPlus /> New user</Button>}
      />
      <Reveal i={1}>
        <UsersTable users={users.data} loading={users.isLoading} selfId={selfId} onEdit={setEditing} />
        {users.isError && <p className="mt-2 text-sm text-destructive">Could not load users.</p>}
      </Reveal>
      {creating && (
        <CreateUserDialog tables={tables} tablesLoading={loading} mutations={mutations} onClose={() => setCreating(false)} />
      )}
      {editing && (
        <EditUserDialog key={editing.id} user={editing} isSelf={editing.id === selfId} tables={tables}
          tablesLoading={loading} mutations={mutations} onClose={() => setEditing(null)} />
      )}
    </Page>
  )
}
