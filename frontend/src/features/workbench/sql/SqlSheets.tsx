// Side sheets: markdown explanation and the transpile comparison.
import { Check, Copy, FlaskConical } from 'lucide-react'
import { toast } from 'sonner'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { ReadonlySql } from './ReadonlySql'
import type { SqlActions } from './useSqlActions'

export function ExplainSheet({ a }: { a: SqlActions }) {
  const ex = a.explain
  const md = ex ? `${ex.explanation}\n\n${ex.steps.map((s, i) => `${i + 1}. ${s}`).join('\n')}` : ''
  return (
    <Sheet open={!!ex} onOpenChange={(o) => !o && a.closeExplain()}>
      <SheetContent className="wb-sheet sm:max-w-lg">
        <SheetHeader>
          <SheetTitle>Explain query</SheetTitle>
          <SheetDescription>Plain-language walkthrough of what this SQL does.</SheetDescription>
        </SheetHeader>
        <div className="wb-md"><Markdown remarkPlugins={[remarkGfm]}>{md}</Markdown></div>
      </SheetContent>
    </Sheet>
  )
}

export function TranspileSheet({ a }: { a: SqlActions }) {
  const t = a.transpile
  const r = t?.result
  const copy = () => {
    if (!r?.sql) return
    void navigator.clipboard.writeText(r.sql).then(() => toast.success('Copied'))
  }
  return (
    <Sheet open={!!t} onOpenChange={(o) => !o && a.closeTranspile()}>
      <SheetContent className="wb-sheet wb-sheet-wide">
        <SheetHeader>
          <SheetTitle>Transpile to {t?.target}</SheetTitle>
          <SheetDescription className="flex flex-wrap items-center gap-2">
            {r?.ok ? <span className="wb-chip" data-tone="ok"><Check />parsed</span> : <span className="wb-chip" data-tone="error">failed</span>}
            {r?.tested_on_target && <span className="wb-chip" data-tone="ok"><FlaskConical />tested on live target</span>}
            {r?.target_message && <span className="text-xs">{r.target_message}</span>}
          </SheetDescription>
        </SheetHeader>
        <div className="wb-compare">
          <div><span className="eyebrow">{r?.source_dialect}</span><ReadonlySql value={t?.sql ?? ''} /></div>
          <div><span className="eyebrow">{r?.target_dialect}</span><ReadonlySql value={r?.sql ?? '-- no output'} /></div>
        </div>
        {[...(r?.errors ?? []), ...(r?.warnings ?? [])].map((m, i) => <p key={i} className="wb-warnline">{m}</p>)}
        <div className="wb-sheet-actions">
          <Button size="sm" variant="outline" onClick={copy} disabled={!r?.sql}><Copy data-icon="inline-start" />Copy</Button>
        </div>
      </SheetContent>
    </Sheet>
  )
}
