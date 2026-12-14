import { PencilSimple, Users } from '@phosphor-icons/react'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { EmptyState } from '@/features/observability/Page'
import { fmtDateTime } from '@/features/observability/format'
import type { AdminUser } from '@/lib/types'

interface Props {
  users: AdminUser[] | undefined
  loading: boolean
  selfId: number | undefined
  onEdit: (u: AdminUser) => void
}

export function UsersTable({ users, loading, selfId, onEdit }: Props) {
  if (loading) return <Skeleton className="h-64 rounded-sm" />
  if (!users?.length) return <EmptyState icon={Users} title="No users" />
  return (
    <div className="data-table-wrap">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>User</TableHead><TableHead>Role</TableHead>
            <TableHead className="hidden md:table-cell">Tables</TableHead><TableHead>Status</TableHead>
            <TableHead className="hidden lg:table-cell">Created</TableHead><TableHead className="w-10" />
          </TableRow>
        </TableHeader>
        <TableBody>
          {users.map((u) => (
            <TableRow key={u.id}>
              <TableCell>
                <span className="flex items-center gap-2.5">
                  <Avatar className="size-7">
                    <AvatarFallback className="accent-gradient-bg text-[11px] font-semibold">{u.username.slice(0, 2).toUpperCase()}</AvatarFallback>
                  </Avatar>
                  <span className="mono text-sm">{u.username}</span>
                  {u.id === selfId && <span className="chip">you</span>}
                </span>
              </TableCell>
              <TableCell><span className="chip" data-tone={u.role === 'admin' ? 'info' : undefined}>{u.role}</span></TableCell>
              <TableCell className="hidden md:table-cell">
                <span className="mono text-xs text-muted-foreground" title={u.allowed_tables?.join(', ')}>
                  {u.allowed_tables ? `${u.allowed_tables.length} tables` : 'all'}
                </span>
              </TableCell>
              <TableCell>
                <span className="flex items-center gap-1.5 text-xs">
                  <span className="status-dot" data-status={u.disabled ? 'error' : 'ok'} />
                  {u.disabled ? 'disabled' : 'active'}
                </span>
              </TableCell>
              <TableCell className="num hidden whitespace-nowrap text-xs text-muted-foreground lg:table-cell">{fmtDateTime(u.created_at)}</TableCell>
              <TableCell>
                <Button variant="ghost" size="icon-sm" onClick={() => onEdit(u)} aria-label={`Edit ${u.username}`}><PencilSimple /></Button>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
