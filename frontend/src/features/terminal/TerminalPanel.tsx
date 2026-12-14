import { useRef } from 'react'
import { TerminalWindow } from '@phosphor-icons/react'
import { useWorkspaceStore } from '@/stores/workspace'
import { TerminalToolbar } from './TerminalToolbar'
import { useTerminalSession } from './useTerminalSession'
import './terminal.css'

/** Simulated shell (xterm.js) over WebSocket for the active datasource. */
export function TerminalPanel() {
  const hostRef = useRef<HTMLDivElement>(null)
  const dsId = useWorkspaceStore((s) => s.activeDatasourceId)
  const datasource = useWorkspaceStore((s) => s.datasources.find((d) => d.id === s.activeDatasourceId))
  const t = useTerminalSession(hostRef, dsId)

  return (
    <section className="term-panel" aria-label="Terminal">
      <TerminalToolbar
        status={t.status}
        datasource={datasource}
        fontSize={t.fontSize}
        onReconnect={t.reconnect}
        onClear={t.clear}
        onCopy={t.copyAll}
        onFont={t.bumpFont}
      />
      <div className="term-body" onClick={t.focus}>
        <div ref={hostRef} className="term-host" />
        {!dsId && (
          <div className="term-empty">
            <TerminalWindow className="size-6 text-primary" />
            <p>Pick a datasource to open a shell.</p>
          </div>
        )}
      </div>
    </section>
  )
}
