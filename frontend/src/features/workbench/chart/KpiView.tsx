// KPI cards with animated numbers (first row, one card per y column).
import { NumberTicker } from '@/components/fx/number-ticker'
import type { QueryResult } from '@/lib/types'

export function KpiView({ result, cols }: { result: QueryResult; cols: string[] }) {
  const row = result.rows[0]
  return (
    <div className="ch-kpis">
      {cols.map((c) => {
        const v = Number(row?.[result.columns.indexOf(c)] ?? 0)
        return (
          <div key={c} className="ch-kpi">
            <span className="eyebrow">{c}</span>
            <NumberTicker
              key={`${c}-${v}`} value={v} decimalPlaces={Number.isInteger(v) ? 0 : 2}
              className="ch-kpi-val num accent-gradient-text"
            />
          </div>
        )
      })}
    </div>
  )
}
