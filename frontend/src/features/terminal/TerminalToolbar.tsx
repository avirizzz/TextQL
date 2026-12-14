import { ArrowsClockwise, Copy, Database, Eraser, Minus, Plus } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import type { Datasource } from '@/lib/types'
import type { SocketStatus } from './shellSocket'

const STATUS = {
  connecting: { dot: 'warn', label: 'connecting' },
  connected: { dot: 'ok', label: 'connected' },
  disconnected: { dot: 'error', label: 'disconnected' },
} as const

interface Props {
  status: SocketStatus
  datasource?: Datasource
  fontSize: number
  onReconnect: () => void
  onClear: () => void
  onCopy: () => void
  onFont: (delta: number) => void
}

export function TerminalToolbar({ status, datasource, fontSize, onReconnect, onClear, onCopy, onFont }: Props) {
  const st = STATUS[status]
  return (
    <div className="term-toolbar" role="toolbar" aria-label="Terminal controls">
      <span className="term-pill" role="status">
        <span className="status-dot" data-status={st.dot} data-pulse={status === 'connecting'} />
        {st.label}
      </span>
      <span className="term-ds" title={datasource?.description}>
        <Database className="size-3" />
        <span className="truncate">{datasource?.name ?? (status === 'connected' ? 'Local shell' : 'No connection')}</span>
        {datasource && <span className="term-kind">{datasource.kind}</span>}
      </span>
      <span className="flex-1" />
      <span className="term-hint">Esc to leave · Tab to complete</span>
      <Button variant="ghost" size="icon-xs" onClick={() => onFont(-1)} disabled={fontSize <= 10} aria-label="Smaller font">
        <Minus />
      </Button>
      <span className="num w-5 text-center text-[11px] text-muted-foreground">{fontSize}</span>
      <Button variant="ghost" size="icon-xs" onClick={() => onFont(1)} disabled={fontSize >= 20} aria-label="Larger font">
        <Plus />
      </Button>
      <Button variant="ghost" size="icon-xs" onClick={onCopy} aria-label="Copy all output" title="Copy all output">
        <Copy />
      </Button>
      <Button variant="ghost" size="icon-xs" onClick={onClear} aria-label="Clear" title="Clear (Ctrl+L)">
        <Eraser />
      </Button>
      <Button variant="ghost" size="icon-xs" onClick={onReconnect} aria-label="Reconnect" title="Reconnect">
        <ArrowsClockwise />
      </Button>
    </div>
  )
}
