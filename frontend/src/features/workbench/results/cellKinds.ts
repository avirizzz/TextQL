// Column kind inference, number formatting and cell ordering.
import type { Cell } from '@/lib/types'

export type ColKind = 'number' | 'bool' | 'text'

/** Infer a column kind from the first non-null values. */
export function inferKind(rows: Cell[][], i: number): ColKind {
  let seen = 0
  let kind: ColKind | null = null
  for (const r of rows) {
    const v = r[i]
    if (v === null || v === undefined) continue
    const k: ColKind = typeof v === 'number' ? 'number' : typeof v === 'boolean' ? 'bool' : 'text'
    if (kind && kind !== k) return 'text'
    kind = k
    if (++seen >= 100) break
  }
  return kind ?? 'text'
}

export function formatNum(n: number): string {
  if (!Number.isFinite(n)) return String(n)
  return Number.isInteger(n) ? n.toLocaleString('en-US') : n.toLocaleString('en-US', { maximumFractionDigits: 6 })
}

/** Total order with NULLs last, numbers numeric, text locale-aware. */
export function compareCells(a: Cell, b: Cell): number {
  if (a === null || a === undefined) return b === null || b === undefined ? 0 : 1
  if (b === null || b === undefined) return -1
  if (typeof a === 'number' && typeof b === 'number') return a - b
  return String(a).localeCompare(String(b), undefined, { numeric: true })
}
