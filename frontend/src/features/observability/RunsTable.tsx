import { Fragment, useState } from 'react'
import { CaretRight, ListBullets } from '@phosphor-icons/react'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Run } from '@/lib/types'
import { fmtCompact, fmtDateTime, fmtMs, fmtUsd } from './format'
import { EmptyState } from './Page'

const TONE: Record<string, string> = { success: 'ok', error: 'bad', running: 'info', cancelled: 'warn' }

export function StatusChip({ status }: { status: string }) {
  return <span className="chip" data-tone={TONE[status] ?? 'info'}>{status}</span>
}

function RunRow({ run }: { run: Run }) {
  const [open, setOpen] = useState(false)
  const expandable = !!(run.sql || run.error)
  return (
    <Fragment>
      <TableRow data-state={open ? 'selected' : undefined} className={expandable ? 'cursor-pointer' : undefined}
        onClick={() => expandable && setOpen(!open)}>
        <TableCell className="w-6 pr-0">
          {expandable && (
            <button type="button" aria-expanded={open} aria-label="Toggle details" className="run-toggle"
              onClick={(e) => { e.stopPropagation(); setOpen(!open) }}>
              <CaretRight className="size-3.5" data-open={open} />
            </button>
          )}
        </TableCell>
        <TableCell className="num whitespace-nowrap text-xs text-muted-foreground">{fmtDateTime(run.created_at)}</TableCell>
        <TableCell className="max-w-72 truncate" title={run.question}>{run.question}</TableCell>
        <TableCell><StatusChip status={run.status} /></TableCell>
        <TableCell className="mono hidden text-xs md:table-cell">{run.intent ?? '—'}</TableCell>
        <TableCell className="num text-right text-xs">{fmtMs(run.latency_ms)}</TableCell>
        <TableCell className="num hidden text-right text-xs lg:table-cell">{fmtCompact(run.tokens_in + run.tokens_out)}</TableCell>
        <TableCell className="num hidden text-right text-xs lg:table-cell">{fmtUsd(run.cost_usd)}</TableCell>
      </TableRow>
      {open && (
        <TableRow className="hover:bg-transparent">
          <TableCell />
          <TableCell colSpan={7}>
            {run.error && <pre className="code-block mb-2 text-destructive">{run.error}</pre>}
            {run.sql && <pre className="code-block">{run.sql}</pre>}
            <p className="mono mt-1.5 text-[11px] text-muted-foreground">
              {run.datasource_id} · retries {run.retries} · run {run.id.slice(0, 8)}
            </p>
          </TableCell>
        </TableRow>
      )}
    </Fragment>
  )
}

export function RunsTable({ runs, loading }: { runs: Run[] | undefined; loading: boolean }) {
  if (loading) return <Skeleton className="h-64 rounded-sm" />
  if (!runs?.length) return <EmptyState icon={ListBullets} title="No runs yet">Questions you ask the agent are listed here.</EmptyState>
  return (
    <div className="data-table-wrap">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className="w-6" />
            <TableHead>When</TableHead>
            <TableHead>Question</TableHead>
            <TableHead>Status</TableHead>
            <TableHead className="hidden md:table-cell">Intent</TableHead>
            <TableHead className="text-right">Latency</TableHead>
            <TableHead className="hidden text-right lg:table-cell">Tokens</TableHead>
            <TableHead className="hidden text-right lg:table-cell">Cost</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>{runs.map((r) => <RunRow key={r.id} run={r} />)}</TableBody>
      </Table>
    </div>
  )
}
