// Chart toolbar: type switcher, x / series pickers, y toggles, PNG export.
import {
  AreaChart as AreaIcon, BarChart3, Download, Gauge, LineChart as LineIcon, PieChart as PieIcon, ScatterChart as ScatterIcon,
  Table2,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import type { ChartSpec, ChartType, QueryResult } from '@/lib/types'
import { CHART_TYPES, columnKinds } from './chartModel'

const ICONS: Record<ChartType, React.ReactNode> = {
  bar: <BarChart3 />, line: <LineIcon />, area: <AreaIcon />, pie: <PieIcon />, scatter: <ScatterIcon />,
  kpi: <Gauge />, table: <Table2 />,
}
const NONE = '__none'

interface Props {
  spec: ChartSpec
  result: QueryResult
  onChange: (patch: Partial<ChartSpec>) => void
  onExport: () => void
}

export function ChartControls({ spec, result, onChange, onExport }: Props) {
  const kinds = columnKinds(result)
  const nums = kinds.filter((k) => k.numeric).map((k) => k.name)
  const showAxes = spec.type !== 'kpi' && spec.type !== 'table'
  const toggleY = (name: string) => {
    const has = spec.y.includes(name)
    const y = has ? spec.y.filter((n) => n !== name) : [...spec.y, name]
    if (y.length) onChange({ y: spec.type === 'pie' || spec.type === 'scatter' ? [name] : y })
  }
  return (
    <div className="ch-controls">
      <ToggleGroup
        type="single" value={spec.type} variant="outline" size="sm" className="ch-types"
        onValueChange={(v) => v && onChange({ type: v as ChartType })} aria-label="Chart type"
      >
        {CHART_TYPES.map((t) => (
          <ToggleGroupItem key={t} value={t} aria-label={t} title={t}>{ICONS[t]}</ToggleGroupItem>
        ))}
      </ToggleGroup>
      {showAxes && (
        <>
          <label className="ch-field">
            <span className="eyebrow">x</span>
            <Select value={spec.x ?? NONE} onValueChange={(v) => onChange({ x: v === NONE ? null : v })}>
              <SelectTrigger size="sm" className="ch-select"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>row #</SelectItem>
                {result.columns.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}
              </SelectContent>
            </Select>
          </label>
          {spec.type !== 'pie' && spec.type !== 'scatter' && (
            <label className="ch-field">
              <span className="eyebrow">series</span>
              <Select value={spec.series ?? NONE} onValueChange={(v) => onChange({ series: v === NONE ? null : v })}>
                <SelectTrigger size="sm" className="ch-select"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value={NONE}>none</SelectItem>
                  {result.columns.filter((c) => c !== spec.x).map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}
                </SelectContent>
              </Select>
            </label>
          )}
        </>
      )}
      {spec.type !== 'table' && (
        <div className="ch-field">
          <span className="eyebrow">y</span>
          <div className="ch-ys">
            {nums.map((n) => (
              <button key={n} className="ch-y" data-on={spec.y.includes(n) || undefined} onClick={() => toggleY(n)}>{n}</button>
            ))}
          </div>
        </div>
      )}
      <span className="flex-1" />
      <Button variant="ghost" size="xs" onClick={onExport} disabled={spec.type === 'table'}>
        <Download data-icon="inline-start" />PNG
      </Button>
    </div>
  )
}
