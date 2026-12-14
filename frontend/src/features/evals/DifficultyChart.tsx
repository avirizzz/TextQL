import { Bar, BarChart, CartesianGrid, Cell, XAxis, YAxis } from 'recharts'
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from '@/components/ui/chart'
import type { DifficultyRow } from './evalReport'

const CONFIG = { accuracy: { label: 'Accuracy %', color: 'var(--chart-1)' } } satisfies ChartConfig
const COLORS: Record<string, string> = {
  easy: 'var(--chart-3)', medium: 'var(--chart-1)', hard: 'var(--chart-2)', ambiguous: 'var(--chart-4)',
}

export function DifficultyChart({ rows }: { rows: DifficultyRow[] }) {
  if (!rows.length) return null
  return (
    <div className="panel p-4">
      <div className="section-head">
        <h3 className="section-title">Accuracy by difficulty</h3>
        <span className="eyebrow">execution match</span>
      </div>
      <ChartContainer config={CONFIG} className="evl-chart">
        <BarChart data={rows} margin={{ left: 0, right: 8, top: 8 }}>
          <CartesianGrid vertical={false} strokeDasharray="3 3" />
          <XAxis dataKey="name" tickLine={false} axisLine={false} />
          <YAxis domain={[0, 100]} tickFormatter={(v: number) => `${v}%`} tickLine={false} axisLine={false} width={40} />
          <ChartTooltip
            content={<ChartTooltipContent formatter={(v, _n, item) => {
              const r = item.payload as DifficultyRow
              return <span className="num">{Number(v).toFixed(1)}%{r.total ? ` (${r.passed}/${r.total})` : ''}</span>
            }} />}
          />
          <Bar dataKey="accuracy" radius={[4, 4, 0, 0]} maxBarSize={56}>
            {rows.map((r) => <Cell key={r.name} fill={COLORS[r.name] ?? 'var(--chart-1)'} />)}
          </Bar>
        </BarChart>
      </ChartContainer>
    </div>
  )
}
