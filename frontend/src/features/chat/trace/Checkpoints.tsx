// Read-only "time travel" view of the thread's graph checkpoints (GET /threads/{id}/checkpoints).
import { useQuery } from '@tanstack/react-query'
import { ClockCounterClockwise } from '@phosphor-icons/react'
import { Skeleton } from '@/components/ui/skeleton'
import { api } from '@/lib/api'
import { parseTs } from '@/lib/utils'
import { useWorkspaceStore } from '@/stores/workspace'
import { fmtClock } from '../format'

export function Checkpoints({ refreshKey }: { refreshKey: number }) {
  const tid = useWorkspaceStore((s) => s.activeThreadId)
  const q = useQuery({
    queryKey: ['checkpoints', tid, refreshKey],
    queryFn: () => api.checkpoints(tid!),
    enabled: !!tid,
  })
  if (!tid) return <p className="trace-empty">Open a thread to see its checkpoints.</p>
  if (q.isLoading) return <Skeleton className="h-24 w-full" />
  if (q.isError) return <p className="trace-empty">Checkpoints unavailable.</p>
  const list = q.data ?? []
  if (!list.length) return <p className="trace-empty">No checkpoints yet.</p>
  return (
    <div className="cp">
      <p className="cp-note"><ClockCounterClockwise className="size-3.5" /> Read-only history of graph state, newest first.</p>
      <ol className="cp-list">
        {[...list].reverse().map((c) => (
          <li key={c.id} className="cp-row">
            <span className="cp-dot" />
            <span className="cp-step num">#{c.step}</span>
            <span className="cp-node mono">{c.node || 'start'}</span>
            <span className="cp-ts num">{fmtClock(parseTs(c.ts).getTime())}</span>
          </li>
        ))}
      </ol>
    </div>
  )
}
