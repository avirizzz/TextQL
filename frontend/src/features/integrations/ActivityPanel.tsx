import { ListMagnifyingGlass } from '@phosphor-icons/react'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { fmtDateTime } from '@/features/observability/format'
import { EmptyState } from '@/features/observability/Page'
import { useMcpActivity } from './useMcp'

export function ActivityPanel() {
  const q = useMcpActivity()
  if (q.isLoading) return <Skeleton className="h-48 rounded-sm" />
  if (!q.data?.length) {
    return <EmptyState icon={ListMagnifyingGlass} title="No MCP activity yet">Calls from connected clients show up here.</EmptyState>
  }
  return (
    <div className="data-table-wrap">
      <Table>
        <TableHeader>
          <TableRow><TableHead>Time</TableHead><TableHead>Action</TableHead><TableHead>Workspace</TableHead></TableRow>
        </TableHeader>
        <TableBody>
          {q.data.map((e) => (
            <TableRow key={e.id}>
              <TableCell className="num text-xs text-muted-foreground">{fmtDateTime(e.ts)}</TableCell>
              <TableCell><code className="text-xs">{e.action}</code></TableCell>
              <TableCell className="text-xs text-muted-foreground">{e.target || '—'}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
