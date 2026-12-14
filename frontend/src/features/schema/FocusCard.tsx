// One-line status bar under the diagram explaining why things are highlighted, with a Clear button.
import { CheckCircle, Crosshair, CursorClick, Warning, X } from '@phosphor-icons/react'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useWorkspaceStore } from '@/stores/workspace'
import { humanize } from './schemaChanges'
import './focus.css'

const list = (names: string[]) =>
  names.length <= 3 ? names.map(humanize).join(', ') : `${names.slice(0, 3).map(humanize).join(', ')} +${names.length - 3}`

type Focus = ReturnType<typeof useWorkspaceStore.getState>['schemaFocus']

function describe(picked: string[], focus: Focus, tables: string[]) {
  if (picked.length) {
    return { tone: 'info', Icon: CursorClick, label: 'Selected', detail: `${list(picked)} — type your question in the chat`, more: [] }
  }
  if (focus?.mode === 'preview' && focus.changes.length) {
    const [first, ...rest] = focus.changes
    return {
      tone: focus.changes.some((c) => c.destructive) ? 'bad' : 'warn', Icon: Warning,
      label: focus.project ? 'Proposed new database' : 'Proposed change',
      detail: `${first.summary}${rest.length ? ` (+${rest.length} more)` : ''} — nothing changes until you approve`,
      more: focus.changes.map((c) => c.summary),
    }
  }
  if (focus?.mode === 'applied') return { tone: 'good', Icon: CheckCircle, label: 'Changed', detail: list(tables), more: [] }
  if (tables.length) return { tone: 'info', Icon: Crosshair, label: 'Used in the answer', detail: list(tables), more: [] }
  return null
}

export function FocusCard() {
  const focus = useWorkspaceStore((s) => s.schemaFocus)
  const hl = useWorkspaceStore((s) => s.highlight)
  const selection = useWorkspaceStore((s) => s.selection)
  const clear = useWorkspaceStore((s) => s.clearHighlight)
  const clearSel = useWorkspaceStore((s) => s.clearSelection)
  const picked = Object.keys(selection)

  const view = describe(picked, focus, hl.tables)
  if (!view) return null
  const { tone, Icon, label, detail, more } = view
  const bar = (
    <div className="fbar" data-tone={tone} role="status">
      <Icon weight="fill" className="fbar-ico" />
      <strong>{label}:</strong>
      <span className="fbar-text">{detail}</span>
      <button type="button" className="fbar-x" onClick={picked.length ? clearSel : clear} aria-label="Clear highlight">
        <X />
      </button>
    </div>
  )
  if (more.length < 2) return bar
  return (
    <Tooltip>
      <TooltipTrigger asChild>{bar}</TooltipTrigger>
      <TooltipContent side="top" className="max-w-80">
        <ul className="fbar-more">{more.map((m, i) => <li key={i}>{m}</li>)}</ul>
      </TooltipContent>
    </Tooltip>
  )
}
