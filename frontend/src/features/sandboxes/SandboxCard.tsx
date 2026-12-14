import {
  ArrowUpRight, Camera, ClockCounterClockwise, DotsThree, DownloadSimple, Table, TerminalWindow, Trash,
} from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Reveal } from '@/features/observability/Page'
import { fmtBytes } from '@/features/observability/format'
import type { SandboxInfo } from '@/lib/types'
import { timeAgo } from '@/lib/utils'
import { api } from '@/lib/api'

export type SandboxAction = 'open' | 'terminal' | 'snapshot' | 'restore' | 'delete'

interface Props {
  sandbox: SandboxInfo
  index: number
  templateName: string
  onAction: (a: SandboxAction, sb: SandboxInfo) => void
}

export function SandboxCard({ sandbox: sb, index, templateName, onAction }: Props) {
  return (
    <Reveal i={index}>
      <article className="sbx-card" aria-label={sb.name}>
        <header className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <h3 className="truncate text-sm font-semibold">{sb.name}</h3>
            <p className="mono truncate text-[11px] text-muted-foreground">{sb.id}</p>
          </div>
          <span className="chip" data-tone="info">{templateName}</span>
        </header>
        <dl className="sbx-meta">
          <div><dt>Size</dt><dd>{fmtBytes(sb.size_bytes)}</dd></div>
          <div><dt>Tables</dt><dd>{sb.tables}</dd></div>
          <div><dt>Snapshots</dt><dd>{sb.snapshots.length}</dd></div>
          <div><dt>Created</dt><dd>{timeAgo(sb.created_at)}</dd></div>
        </dl>
        <footer className="flex items-center gap-1.5">
          <Button size="sm" onClick={() => onAction('open', sb)}>
            Open <ArrowUpRight />
          </Button>
          <Button size="sm" variant="outline" onClick={() => onAction('terminal', sb)}>
            <TerminalWindow /> Terminal
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button size="icon-sm" variant="ghost" className="ml-auto" aria-label={`More actions for ${sb.name}`}>
                <DotsThree />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-48">
              <DropdownMenuItem onSelect={() => onAction('snapshot', sb)}><Camera /> Take snapshot</DropdownMenuItem>
              <DropdownMenuItem onSelect={() => onAction('restore', sb)} disabled={!sb.snapshots.length}>
                <ClockCounterClockwise /> Restore snapshot
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <a href={api.exportSandboxUrl(sb.id)} download={`${sb.name}.sql`}><DownloadSimple /> Export .sql</a>
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem variant="destructive" onSelect={() => onAction('delete', sb)}>
                <Trash /> Delete
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </footer>
        <Table className="sbx-watermark" aria-hidden />
      </article>
    </Reveal>
  )
}
