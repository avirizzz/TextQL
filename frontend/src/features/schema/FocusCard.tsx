// Floating explainer: where the agent is pointing and, for proposals, exactly what would change.
import { Crosshair, MinusCircle, PencilSimple, PlusCircle, Table, Warning, X } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { useWorkspaceStore } from '@/stores/workspace'
import type { SchemaChange } from '@/lib/event-types'
import { humanize } from './schemaChanges'
import './focus.css'

const ICON = {
  add_table: PlusCircle, add_column: PlusCircle, add_index: PlusCircle, add_view: PlusCircle,
  drop_table: MinusCircle, drop_column: MinusCircle, drop_view: MinusCircle,
  rename_table: PencilSimple, rename_column: PencilSimple, data: Table,
} as const

const tone = (c: SchemaChange) => (c.destructive || c.op.startsWith('drop') ? 'bad' : c.op.startsWith('add') ? 'good' : 'neutral')

export function FocusCard() {
  const focus = useWorkspaceStore((s) => s.schemaFocus)
  const clear = useWorkspaceStore((s) => s.clearHighlight)
  const hl = useWorkspaceStore((s) => s.highlight)
  if (!focus || (!focus.note && !focus.changes.length && !hl.tables.length)) return null
  const preview = focus.mode === 'preview'
  return (
    <aside className="fc glass" data-mode={focus.mode} aria-live="polite">
      <header className="fc-head">
        {preview ? <Warning weight="fill" /> : <Crosshair weight="bold" />}
        <strong>{preview ? 'Proposed changes' : 'Where this lives'}</strong>
        <Button variant="ghost" size="icon-sm" onClick={clear} aria-label="Clear highlight"><X /></Button>
      </header>
      {focus.note && <p className="fc-note">{focus.note}</p>}
      {!preview && hl.tables.length > 0 && (
        <ul className="fc-list">
          {hl.tables.map((t) => (
            <li key={t}><Table /> <span><b>{humanize(t)}</b>{focus.reasons[t] && <em> — {focus.reasons[t]}</em>}</span></li>
          ))}
        </ul>
      )}
      {focus.changes.length > 0 && (
        <ul className="fc-list">
          {focus.changes.map((c, i) => {
            const Icon = ICON[c.op as keyof typeof ICON] ?? PencilSimple
            return <li key={i} data-tone={tone(c)}><Icon weight="fill" /> <span>{c.summary}</span></li>
          })}
        </ul>
      )}
      {preview && <p className="fc-foot">Nothing changes until you approve it.</p>}
    </aside>
  )
}
