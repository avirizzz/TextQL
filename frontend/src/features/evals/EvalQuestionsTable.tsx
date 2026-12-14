import { Fragment, useMemo, useState } from 'react'
import { CaretRight, CheckCircle, XCircle } from '@phosphor-icons/react'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import type { EvalQuestion } from './evalReport'

const ALL = '__all__'
type Status = 'all' | 'passed' | 'failed'

function Row({ q }: { q: EvalQuestion }) {
  const [open, setOpen] = useState(false)
  return (
    <Fragment>
      <TableRow className="cursor-pointer" onClick={() => setOpen(!open)} data-state={open ? 'selected' : undefined}>
        <TableCell className="w-6 pr-0">
          <button type="button" className="run-toggle" aria-expanded={open} aria-label={`Details for question ${q.id}`}
            onClick={(e) => { e.stopPropagation(); setOpen(!open) }}>
            <CaretRight className="size-3.5" data-open={open} />
          </button>
        </TableCell>
        <TableCell className="num text-xs text-muted-foreground">{q.id}</TableCell>
        <TableCell className="max-w-96 truncate" title={q.question}>{q.question}</TableCell>
        <TableCell><span className="chip">{q.difficulty}</span></TableCell>
        <TableCell className="hidden md:table-cell">
          <span className="flex flex-wrap gap-1">{q.tags.slice(0, 3).map((t) => <span key={t} className="chip">{t}</span>)}</span>
        </TableCell>
        <TableCell className="text-right">
          {q.passed
            ? <CheckCircle className="ml-auto size-4 text-[var(--success)]" aria-label="Passed" />
            : <XCircle className="ml-auto size-4 text-destructive" aria-label="Failed" />}
        </TableCell>
      </TableRow>
      {open && (
        <TableRow className="hover:bg-transparent">
          <TableCell />
          <TableCell colSpan={5}>
            <p className="mb-2 text-sm">{q.question}</p>
            <div className="evl-diff">
              <div><p className="eyebrow mb-1">Gold SQL</p><pre className="code-block">{q.gold_sql || '—'}</pre></div>
              <div><p className="eyebrow mb-1">Generated SQL</p><pre className="code-block">{q.generated_sql ?? '—'}</pre></div>
            </div>
            {q.error && <pre className="code-block mt-2 text-destructive">{q.error}</pre>}
          </TableCell>
        </TableRow>
      )}
    </Fragment>
  )
}

export function EvalQuestionsTable({ questions }: { questions: EvalQuestion[] }) {
  const [status, setStatus] = useState<Status>('all')
  const [difficulty, setDifficulty] = useState(ALL)
  const [tag, setTag] = useState(ALL)
  const difficulties = useMemo(() => [...new Set(questions.map((q) => q.difficulty))].sort(), [questions])
  const tags = useMemo(() => [...new Set(questions.flatMap((q) => q.tags))].sort(), [questions])
  const shown = questions.filter((q) =>
    (status === 'all' || q.passed === (status === 'passed')) &&
    (difficulty === ALL || q.difficulty === difficulty) && (tag === ALL || q.tags.includes(tag)))

  return (
    <section aria-labelledby="evl-q">
      <div className="section-head flex-wrap">
        <h3 id="evl-q" className="section-title">Questions <span className="num text-muted-foreground">({shown.length}/{questions.length})</span></h3>
        <div className="flex flex-wrap items-center gap-2">
          <ToggleGroup type="single" variant="outline" value={status} aria-label="Result filter"
            onValueChange={(v) => v && setStatus(v as Status)}>
            <ToggleGroupItem value="all" className="px-3">All</ToggleGroupItem>
            <ToggleGroupItem value="passed" className="px-3">Passed</ToggleGroupItem>
            <ToggleGroupItem value="failed" className="px-3">Failed</ToggleGroupItem>
          </ToggleGroup>
          <Select value={difficulty} onValueChange={setDifficulty}>
            <SelectTrigger className="w-36" aria-label="Difficulty"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>Any difficulty</SelectItem>
              {difficulties.map((d) => <SelectItem key={d} value={d}>{d}</SelectItem>)}
            </SelectContent>
          </Select>
          <Select value={tag} onValueChange={setTag}>
            <SelectTrigger className="w-36" aria-label="Tag"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>Any tag</SelectItem>
              {tags.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
      </div>
      <div className="data-table-wrap">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="w-6" /><TableHead>#</TableHead><TableHead>Question</TableHead>
              <TableHead>Difficulty</TableHead><TableHead className="hidden md:table-cell">Tags</TableHead>
              <TableHead className="text-right">Result</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {shown.map((q) => <Row key={q.id} q={q} />)}
            {!shown.length && (
              <TableRow><TableCell colSpan={6} className="py-8 text-center text-xs text-muted-foreground">No questions match these filters.</TableCell></TableRow>
            )}
          </TableBody>
        </Table>
      </div>
    </section>
  )
}
