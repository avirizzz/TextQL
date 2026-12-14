// Chart spec derivation + data shaping. Series keys are s0..sN so labels with spaces stay CSS-safe.
import type { Cell, ChartSpec, ChartType, QueryResult } from '@/lib/types'

export const CHART_TYPES: ChartType[] = ['bar', 'line', 'area', 'pie', 'scatter', 'kpi', 'table']
export const PALETTE = ['var(--chart-1)', 'var(--chart-2)', 'var(--chart-3)', 'var(--chart-4)', 'var(--chart-5)']

const isNum = (v: Cell) => typeof v === 'number' && Number.isFinite(v)
const DATE_RE = /^\d{4}-\d{2}(-\d{2})?([ T]\d{2}:\d{2})?/

export function columnKinds(r: QueryResult) {
  return r.columns.map((name, i) => {
    const vals = r.rows.map((row) => row[i]).filter((v) => v !== null)
    const numeric = vals.length > 0 && vals.every(isNum)
    const date = !numeric && vals.length > 0 && vals.every((v) => typeof v === 'string' && DATE_RE.test(v))
    return { name, numeric, date }
  })
}

/** Pick a sensible default chart from the shape of the result. */
export function deriveSpec(r: QueryResult): ChartSpec {
  const kinds = columnKinds(r)
  const nums = kinds.filter((k) => k.numeric).map((k) => k.name)
  const cats = kinds.filter((k) => !k.numeric)
  const base = { x: null, y: [] as string[], series: null, title: '' }
  if (!r.rows.length || !nums.length) return { ...base, type: 'table' }
  if (r.rows.length === 1) return { ...base, type: 'kpi', y: nums.slice(0, 4) }
  const cat = cats.find((c) => c.date) ?? cats[0]
  if (!cat) {
    return nums.length >= 2 ? { ...base, type: 'scatter', x: nums[0], y: [nums[1]] } : { ...base, type: 'bar', x: null, y: nums }
  }
  const type: ChartType = cat.date ? 'line' : nums.length === 1 && r.rows.length <= 6 ? 'pie' : 'bar'
  const third = cats.find((c) => c.name !== cat.name && !c.date)
  const series = type === 'bar' && nums.length === 1 && third ? third.name : null
  return { ...base, type, x: cat.name, y: series ? [nums[0]] : nums.slice(0, 3), series }
}

/** True when every column the spec references exists in the result. */
export function specFits(s: ChartSpec, r: QueryResult): boolean {
  const has = (c: string | null) => c === null || r.columns.includes(c)
  return has(s.x) && has(s.series) && s.y.every((c) => r.columns.includes(c))
}

export interface ChartData {
  rows: Record<string, string | number | null>[]
  /** s0..sN keys with their display label. */
  keys: { key: string; label: string }[]
}

/** Shape rows for Recharts: x under "x", values under s0..sN (pivoted when a series column is set). */
export function shapeData(r: QueryResult, spec: ChartSpec): ChartData {
  const col = (n: string | null) => (n ? r.columns.indexOf(n) : -1)
  const xi = col(spec.x)
  const si = col(spec.series)
  const toNum = (v: Cell) => (typeof v === 'number' ? v : v === null ? null : Number(v))
  if (si >= 0 && spec.y[0]) {
    const yi = col(spec.y[0])
    const labels: string[] = []
    const byX = new Map<string, Record<string, string | number | null>>()
    for (const row of r.rows) {
      const lab = String(row[si])
      if (!labels.includes(lab)) labels.push(lab)
      const x = String(row[xi])
      const rec = byX.get(x) ?? { x }
      rec[`s${labels.indexOf(lab)}`] = toNum(row[yi])
      byX.set(x, rec)
    }
    return { rows: [...byX.values()], keys: labels.map((label, i) => ({ key: `s${i}`, label })) }
  }
  const ys = spec.y.map((n) => col(n)).filter((i) => i >= 0)
  return {
    rows: r.rows.map((row, n) => ({
      x: xi >= 0 ? (typeof row[xi] === 'number' ? (row[xi] as number) : String(row[xi])) : n + 1,
      ...Object.fromEntries(ys.map((yi, k) => [`s${k}`, toNum(row[yi])])),
    })),
    keys: ys.map((yi, k) => ({ key: `s${k}`, label: r.columns[yi] })),
  }
}

export const compact = (n: number) =>
  Math.abs(n) >= 1000 ? Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 }).format(n) : String(n)
