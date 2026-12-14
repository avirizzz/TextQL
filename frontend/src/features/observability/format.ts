import { parseTs } from '@/lib/utils'

export function fmtBytes(n: number): string {
  if (n < 1024) return `${n} B`
  const units = ['KB', 'MB', 'GB']
  let v = n / 1024
  let i = 0
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024
    i++
  }
  return `${v.toFixed(v < 10 ? 1 : 0)} ${units[i]}`
}

/** Milliseconds as a ticker-friendly value + unit. */
export function splitMs(ms: number): { value: number; unit: string; decimals: number } {
  return ms >= 1000 ? { value: ms / 1000, unit: 's', decimals: 2 } : { value: ms, unit: 'ms', decimals: 0 }
}

export function fmtMs(ms: number): string {
  const s = splitMs(ms)
  return `${s.value.toFixed(s.decimals)} ${s.unit}`
}

export function fmtUsd(n: number): string {
  return n >= 1 ? `$${n.toFixed(2)}` : `$${n.toFixed(4)}`
}

export function fmtCompact(n: number): string {
  return Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 }).format(n)
}

export function fmtDateTime(iso: string): string {
  return parseTs(iso).toLocaleString(undefined, {
    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
  })
}

export function fmtTime(iso: string): string {
  return parseTs(iso).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
}
