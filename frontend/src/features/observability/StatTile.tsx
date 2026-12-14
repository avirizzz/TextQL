import type { ReactNode } from 'react'
import { NumberTicker } from '@/components/fx/number-ticker'
import { Skeleton } from '@/components/ui/skeleton'

interface StatTileProps {
  label: string
  value: number | null | undefined
  decimals?: number
  prefix?: string
  suffix?: string
  hint?: ReactNode
  tone?: 'good' | 'bad'
  loading?: boolean
}

/** KPI tile with an animated mono numeral. */
export function StatTile({ label, value, decimals = 0, prefix, suffix, hint, tone, loading }: StatTileProps) {
  return (
    <div className="stat-tile" data-tone={tone}>
      <span className="stat-label">{label}</span>
      {loading ? (
        <Skeleton className="h-8 w-24" />
      ) : (
        <div className="stat-value">
          {value == null ? (
            <span>—</span>
          ) : (
            <>
              {prefix}
              <NumberTicker
                value={value}
                decimalPlaces={decimals}
                className="tracking-tight text-inherit dark:text-inherit"
              />
              {suffix && <span className="stat-unit">{suffix}</span>}
            </>
          )}
        </div>
      )}
      {hint && <span className="stat-hint">{hint}</span>}
    </div>
  )
}
