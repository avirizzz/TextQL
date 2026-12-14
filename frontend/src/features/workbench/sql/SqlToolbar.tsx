// Editor toolbar: Run + analysis/assist actions. Transpile is a dropdown of target dialects.
import {
  BookOpen, CaretDown, Check, Eraser, MagicWand, MagnifyingGlass, Play, SpinnerGap, Translate,
} from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import type { Dialect } from '@/lib/types'
import type { SqlActions } from './useSqlActions'

const TARGETS: { id: Dialect; label: string }[] = [
  { id: 'postgres', label: 'PostgreSQL' },
  { id: 'mysql', label: 'MySQL' },
]

interface Props { a: SqlActions; hasError: boolean; onClear: () => void }

export function SqlToolbar({ a, hasError, onClear }: Props) {
  const idle = a.busy === null
  const spin = (k: string, icon: React.ReactNode) =>
    a.busy === k ? <SpinnerGap className="animate-spin" data-icon="inline-start" /> : icon
  return (
    <div className="wb-toolbar" role="toolbar" aria-label="SQL actions">
      <Button className="wb-run" size="sm" onClick={a.run} disabled={!idle}>
        {spin('run', <Play weight="fill" data-icon="inline-start" />)}
        Run
        <span className="wb-run-kbd mono">⌘↵</span>
      </Button>
      <span className="wb-sep" />
      <Button variant="ghost" size="xs" onClick={a.validate} disabled={!idle}>
        {spin('validate', <Check data-icon="inline-start" />)}Validate
      </Button>
      <Button variant="ghost" size="xs" onClick={a.planSql} disabled={!idle}>
        {spin('plan', <MagnifyingGlass data-icon="inline-start" />)}Plan
      </Button>
      <Button variant="ghost" size="xs" onClick={a.fixSql} disabled={!idle} data-hot={hasError || undefined}>
        {spin('fix', <MagicWand data-icon="inline-start" />)}Fix with AI
      </Button>
      <Button variant="ghost" size="xs" onClick={a.explainSql} disabled={!idle}>
        {spin('explain', <BookOpen data-icon="inline-start" />)}Explain
      </Button>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="xs" disabled={!idle}>
            {spin('transpile', <Translate data-icon="inline-start" />)}Transpile
            <CaretDown data-icon="inline-end" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start">
          <DropdownMenuLabel>Convert to</DropdownMenuLabel>
          {TARGETS.map((t) => (
            <DropdownMenuItem key={t.id} onSelect={() => a.transpileSql(t.id)}>{t.label}</DropdownMenuItem>
          ))}
        </DropdownMenuContent>
      </DropdownMenu>
      <span className="flex-1" />
      <Button variant="ghost" size="icon-xs" onClick={onClear} aria-label="Clear editor" title="Clear editor">
        <Eraser />
      </Button>
    </div>
  )
}
