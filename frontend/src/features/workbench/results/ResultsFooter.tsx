// Results footer: counts, timing, truncated badge, pagination and exports.
import { CaretLeft, CaretRight, Check, ClipboardText, DownloadSimple, FileCode, Scissors, Timer } from '@phosphor-icons/react'
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import type { QueryResult } from '@/lib/types'
import { download, toCsv, toJson, toTsv } from './exporters'

const PAGE_SIZES = [50, 100, 500]
interface Props {
  result: QueryResult
  page: number
  pageSize: number
  onPage: (p: number) => void
  onPageSize: (n: number) => void
}

export function ResultsFooter({ result, page, pageSize, onPage, onPageSize }: Props) {
  const [copied, setCopied] = useState(false)
  const total = result.rows.length
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const from = total ? page * pageSize + 1 : 0
  const to = Math.min(total, (page + 1) * pageSize)
  const copy = () =>
    void navigator.clipboard.writeText(toTsv(result)).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 1400)
    })
  return (
    <footer className="rt-foot mono">
      <span className="num"><b>{result.row_count.toLocaleString()}</b> rows</span>
      <span className="rt-foot-item"><Timer />{result.elapsed_ms.toFixed(1)} ms</span>
      <span className="num text-muted-foreground">{result.columns.length} cols</span>
      {result.truncated && <span className="wb-chip" data-tone="warn"><Scissors />truncated</span>}
      <span className="flex-1" />
      <Select value={String(pageSize)} onValueChange={(v) => onPageSize(Number(v))}>
        <SelectTrigger size="sm" className="rt-size" aria-label="Rows per page"><SelectValue /></SelectTrigger>
        <SelectContent>{PAGE_SIZES.map((n) => <SelectItem key={n} value={String(n)}>{n} / page</SelectItem>)}</SelectContent>
      </Select>
      <Button variant="ghost" size="icon-xs" disabled={page === 0} onClick={() => onPage(page - 1)} aria-label="Previous page">
        <CaretLeft />
      </Button>
      <span className="num rt-range">{from}–{to} of {total}</span>
      <Button variant="ghost" size="icon-xs" disabled={page >= pages - 1} onClick={() => onPage(page + 1)} aria-label="Next page">
        <CaretRight />
      </Button>
      <span className="wb-sep" />
      <Button variant="ghost" size="xs" onClick={copy}>
        {copied ? <Check data-icon="inline-start" /> : <ClipboardText data-icon="inline-start" />}Copy
      </Button>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="xs"><DownloadSimple data-icon="inline-start" />Export</Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" side="top">
          <DropdownMenuItem onSelect={() => download('result.csv', toCsv(result), 'text/csv')}>
            <DownloadSimple />CSV
          </DropdownMenuItem>
          <DropdownMenuItem onSelect={() => download('result.json', toJson(result), 'application/json')}>
            <FileCode />JSON
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </footer>
  )
}
