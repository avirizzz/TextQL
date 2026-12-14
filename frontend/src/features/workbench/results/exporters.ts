// Client-side exports for a QueryResult: CSV, JSON, clipboard (TSV).
import type { Cell, QueryResult } from '@/lib/types'

const csvCell = (v: Cell) => {
  if (v === null) return ''
  const s = String(v)
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
}

export const toCsv = (r: QueryResult) => [r.columns.map(csvCell), ...r.rows.map((row) => row.map(csvCell))]
  .map((l) => l.join(',')).join('\n')

export const toJson = (r: QueryResult) =>
  JSON.stringify(r.rows.map((row) => Object.fromEntries(r.columns.map((c, i) => [c, row[i]]))), null, 2)

export const toTsv = (r: QueryResult) =>
  [r.columns, ...r.rows.map((row) => row.map((v) => (v === null ? '' : String(v))))].map((l) => l.join('\t')).join('\n')

export function download(name: string, text: string, mime: string) {
  const url = URL.createObjectURL(new Blob([text], { type: mime }))
  const a = Object.assign(document.createElement('a'), { href: url, download: name })
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export function downloadDataUrl(name: string, url: string) {
  Object.assign(document.createElement('a'), { href: url, download: name }).click()
}
