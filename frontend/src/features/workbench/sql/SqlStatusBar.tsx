// Editor status bar: dialect, cursor, selection, access mode and validation state.
import { Database, Flask, Lock, ShieldCheck, Warning } from '@phosphor-icons/react'
import type { Datasource, ValidationResult } from '@/lib/types'
import type { CursorInfo } from './SqlEditor'

interface Props { ds: Datasource | undefined; cursor: CursorInfo; validation: ValidationResult | null }

export function SqlStatusBar({ ds, cursor, validation }: Props) {
  const sandbox = ds?.kind === 'sandbox'
  return (
    <div className="wb-status mono">
      <span className="wb-status-item"><Database /> {ds?.dialect ?? 'sql'}</span>
      <span className="wb-status-item" data-tone={sandbox ? 'warn' : 'ok'}>
        {sandbox ? <Flask /> : <Lock />}
        {sandbox ? 'sandbox · writes need approval' : 'read-only'}
      </span>
      {validation && (
        <span className="wb-status-item" data-tone={validation.ok ? 'ok' : 'error'}>
          {validation.ok ? <ShieldCheck /> : <Warning />}
          {validation.ok ? `valid · ${validation.statement_kind}` : `${validation.errors.length} error(s)`}
          {validation.warnings.length > 0 && ` · ${validation.warnings.length} warning(s)`}
        </span>
      )}
      <span className="flex-1" />
      {cursor.selected > 0 && <span>{cursor.selected} selected</span>}
      <span className="num">Ln {cursor.line}, Col {cursor.col}</span>
    </div>
  )
}
