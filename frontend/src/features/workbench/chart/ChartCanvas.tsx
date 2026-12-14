// Recharts renderer for each chart type, using the shadcn ChartContainer + theme colors.
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, Scatter, ScatterChart,
  XAxis, YAxis,
} from 'recharts'
import {
  ChartContainer, ChartLegend, ChartLegendContent, ChartTooltip, ChartTooltipContent, type ChartConfig,
} from '@/components/ui/chart'
import type { ChartSpec } from '@/lib/types'
import { compact, PALETTE, type ChartData } from './chartModel'

const AXIS = { tickLine: false, axisLine: false, tickMargin: 8 } as const

interface Props { spec: ChartSpec; data: ChartData }

export function ChartCanvas({ spec, data }: Props) {
  const config: ChartConfig = Object.fromEntries(
    data.keys.map((k, i) => [k.key, { label: k.label, color: PALETTE[i % PALETTE.length] }]),
  )
  const tip = <ChartTooltip content={<ChartTooltipContent indicator="line" />} />
  const legend = data.keys.length > 1 ? <ChartLegend content={<ChartLegendContent />} /> : null
  const grid = <CartesianGrid vertical={false} strokeDasharray="3 4" />
  const axes = (
    <>
      <XAxis dataKey="x" {...AXIS} minTickGap={16} />
      <YAxis {...AXIS} width={44} tickFormatter={compact} />
    </>
  )
  const grads = (
    <defs>
      {data.keys.map((k) => (
        <linearGradient key={k.key} id={`g-${k.key}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={`var(--color-${k.key})`} stopOpacity={0.95} />
          <stop offset="100%" stopColor={`var(--color-${k.key})`} stopOpacity={0.15} />
        </linearGradient>
      ))}
    </defs>
  )
  const margin = { top: 12, right: 16, bottom: 4, left: 0 }

  if (spec.type === 'pie') {
    const key = data.keys[0]?.key ?? 's0'
    return (
      <ChartContainer config={config} className="ch-canvas">
        <PieChart>
          <ChartTooltip content={<ChartTooltipContent nameKey="x" hideLabel />} />
          <Pie data={data.rows} dataKey={key} nameKey="x" innerRadius="48%" outerRadius="78%" paddingAngle={2} strokeWidth={0} label={false}>
            {data.rows.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
          </Pie>
          <ChartLegend content={<ChartLegendContent nameKey="x" />} />
        </PieChart>
      </ChartContainer>
    )
  }
  if (spec.type === 'scatter') {
    return (
      <ChartContainer config={config} className="ch-canvas">
        <ScatterChart margin={margin}>
          {grid}
          <XAxis dataKey="x" type="number" name={spec.x ?? 'x'} {...AXIS} tickFormatter={compact} />
          <YAxis dataKey="s0" type="number" name={data.keys[0]?.label} {...AXIS} width={44} tickFormatter={compact} />
          <ChartTooltip cursor={{ strokeDasharray: '3 3' }} content={<ChartTooltipContent indicator="dot" />} />
          <Scatter data={data.rows} fill="var(--color-s0)" fillOpacity={0.75} />
        </ScatterChart>
      </ChartContainer>
    )
  }
  if (spec.type === 'line') {
    return (
      <ChartContainer config={config} className="ch-canvas">
        <LineChart data={data.rows} margin={margin}>
          {grid}{axes}{tip}{legend}
          {data.keys.map((k) => (
            <Line key={k.key} dataKey={k.key} type="monotone" stroke={`var(--color-${k.key})`} strokeWidth={2.25} dot={data.rows.length < 40} connectNulls />
          ))}
        </LineChart>
      </ChartContainer>
    )
  }
  if (spec.type === 'area') {
    return (
      <ChartContainer config={config} className="ch-canvas">
        <AreaChart data={data.rows} margin={margin}>
          {grads}{grid}{axes}{tip}{legend}
          {data.keys.map((k) => (
            <Area key={k.key} dataKey={k.key} type="monotone" stroke={`var(--color-${k.key})`} strokeWidth={2} fill={`url(#g-${k.key})`} fillOpacity={0.5} connectNulls />
          ))}
        </AreaChart>
      </ChartContainer>
    )
  }
  return (
    <ChartContainer config={config} className="ch-canvas">
      <BarChart data={data.rows} margin={margin}>
        {grads}{grid}{axes}{tip}{legend}
        {data.keys.map((k) => (
          <Bar key={k.key} dataKey={k.key} fill={`url(#g-${k.key})`} radius={[5, 5, 0, 0]} maxBarSize={48} />
        ))}
      </BarChart>
    </ChartContainer>
  )
}
