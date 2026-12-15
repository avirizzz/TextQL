import { Check, ShieldCheck, Warning, X } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { fmtDateTime } from '@/features/observability/format'
import { EmptyState } from '@/features/observability/Page'
import { useSessionStore } from '@/stores/session'
import { useDecide, useMcpProposals } from './useMcp'

const TONE: Record<string, string> = { pending: 'warn', applied: 'ok', failed: 'bad', rejected: 'bad', expired: 'warn' }

export function ProposalsPanel() {
  const q = useMcpProposals()
  const decide = useDecide()
  const canWrite = useSessionStore((s) => s.user?.role === 'admin' || s.user?.role === 'analyst')
  if (q.isLoading) return <Skeleton className="h-48 rounded-sm" />
  if (!q.data?.length) {
    return (
      <EmptyState icon={ShieldCheck} title="No proposals">
        When an AI client proposes a change, it waits here until you approve it.
      </EmptyState>
    )
  }
  return (
    <ul className="mcp-list">
      {q.data.map((p) => (
        <li key={p.id} className="mcp-proposal" data-status={p.status}>
          <div className="flex flex-wrap items-center gap-2">
            <span className="chip" data-tone={TONE[p.status] ?? 'warn'}>{p.status}</span>
            {p.destructive && <span className="chip gap-1" data-tone="bad"><Warning className="size-3" /> destructive</span>}
            <span className="text-xs text-muted-foreground">
              {p.proposer} · {fmtDateTime(p.created_at)}
            </span>
          </div>
          {p.reason && <p className="text-sm">{p.reason}</p>}
          <pre className="mcp-code"><code>{p.statements.join(';\n')}</code></pre>
          {p.result && <p className="text-xs text-muted-foreground">{p.result}</p>}
          {p.status === 'pending' && (
            <div className="flex gap-2">
              <Button size="sm" disabled={!canWrite || decide.isPending}
                onClick={() => decide.mutate({ id: p.id, approve: true })}>
                <Check /> Approve and apply
              </Button>
              <Button size="sm" variant="outline" disabled={!canWrite || decide.isPending}
                onClick={() => decide.mutate({ id: p.id, approve: false })}>
                <X /> Reject
              </Button>
            </div>
          )}
        </li>
      ))}
    </ul>
  )
}
