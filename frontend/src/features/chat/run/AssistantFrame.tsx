import type { ReactNode } from 'react'
import { LogoMark } from '@/components/layout/Logo'

export type TurnStatus = 'running' | 'approval' | 'clarification' | 'error'

const statusLabel: Record<TurnStatus, string> = {
  running: 'Working',
  approval: 'Awaiting approval',
  clarification: 'Awaiting a reply',
  error: 'Run stopped',
}

export function AssistantFrame({ status, children }: { status?: TurnStatus; children: ReactNode }) {
  return (
    <article className="turn" aria-label="Assistant response">
      <header className="turn-header">
        <span className="turn-logo"><LogoMark /></span>
        <strong>TextQL</strong>
        {status && (
          <span className="turn-status" data-status={status} role="status">
            <span aria-hidden="true" /> {statusLabel[status]}
          </span>
        )}
      </header>
      <div className="turn-body">{children}</div>
    </article>
  )
}
