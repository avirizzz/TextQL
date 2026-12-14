// Cell rendering: NULL chips, numeric mono alignment, booleans, truncation.
import type { Cell } from '@/lib/types'
import { formatNum, type ColKind } from './cellKinds'

export function CellValue({ v, kind }: { v: Cell; kind: ColKind }) {
  if (v === null || v === undefined) return <span className="rt-null">NULL</span>
  if (kind === 'bool') return <span className="rt-bool" data-v={String(v)}>{String(v)}</span>
  if (kind === 'number') return <span className="num">{typeof v === 'number' ? formatNum(v) : String(v)}</span>
  const s = String(v)
  return <span title={s.length > 40 ? s : undefined}>{s}</span>
}
