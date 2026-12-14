import { ArrowsClockwise, FileText, ShieldCheck, ShieldWarning } from '@phosphor-icons/react'
import { useQueryClient } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { fmtDateTime } from './format'
import { EmptyState } from './Page'
import { useAudit, useAuditVerify } from './useObservability'

const ALL = '__all__'

function VerifyBadge() {
  const q = useAuditVerify(true)
  if (q.isLoading) return <Skeleton className="h-5 w-32" />
  if (q.isError) return <span className="chip" data-tone="warn">verify unavailable</span>
  const ok = q.data?.ok
  const Icon = ok ? ShieldCheck : ShieldWarning
  return (
    <span className="chip gap-1" data-tone={ok ? 'ok' : 'bad'} role="status">
      <Icon className="size-3" />
      {ok ? 'hash chain intact' : `chain broken at #${q.data?.broken_id}`}
    </span>
  )
}

interface Props {
  action: string | null
  onAction: (a: string | null) => void
}

export function AuditPanel({ action, onAction }: Props) {
  const qc = useQueryClient()
  const all = useAudit(null, true)
  const filtered = useAudit(action, !!action)
  const q = action ? filtered : all
  const actions = [...new Set((all.data ?? []).map((e) => e.action))].sort()

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <Select value={action ?? ALL} onValueChange={(v) => onAction(v === ALL ? null : v)}>
          <SelectTrigger className="w-52" aria-label="Filter by action"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>All actions</SelectItem>
            {actions.map((a) => <SelectItem key={a} value={a}>{a}</SelectItem>)}
          </SelectContent>
        </Select>
        <VerifyBadge />
        <Button variant="ghost" size="sm" className="ml-auto"
          onClick={() => void qc.invalidateQueries({ queryKey: ['audit'] }).then(() => qc.invalidateQueries({ queryKey: ['audit-verify'] }))}>
          <ArrowsClockwise /> Re-verify
        </Button>
      </div>
      {q.isLoading ? <Skeleton className="h-64 rounded-sm" /> : !q.data?.length ? (
        <EmptyState icon={FileText} title="No audit events">Nothing matches this filter.</EmptyState>
      ) : (
        <div className="data-table-wrap">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>#</TableHead><TableHead>Time</TableHead><TableHead>User</TableHead>
                <TableHead>Action</TableHead><TableHead className="hidden md:table-cell">Target</TableHead>
                <TableHead className="hidden lg:table-cell">IP</TableHead><TableHead className="hidden lg:table-cell">Hash</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {q.data.map((e) => (
                <TableRow key={e.id}>
                  <TableCell className="num text-xs text-muted-foreground">{e.id}</TableCell>
                  <TableCell className="num whitespace-nowrap text-xs">{fmtDateTime(e.ts)}</TableCell>
                  <TableCell className="mono text-xs">{e.username}</TableCell>
                  <TableCell><span className="chip" data-tone="info">{e.action}</span></TableCell>
                  <TableCell className="mono hidden max-w-56 truncate text-xs md:table-cell" title={e.target}>{e.target || '—'}</TableCell>
                  <TableCell className="mono hidden text-xs lg:table-cell">{e.ip ?? '—'}</TableCell>
                  <TableCell className="mono hidden text-[11px] text-muted-foreground lg:table-cell" title={e.hash}>{e.hash.slice(0, 10)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  )
}
