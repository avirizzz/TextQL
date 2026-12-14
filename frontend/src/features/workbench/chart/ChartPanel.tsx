// Chart tab: renders workspace.chartSpec (or one derived from the last result) with editable pickers.
import { useMemo, useRef } from 'react'
import { toPng } from 'html-to-image'
import { ChartNoAxesCombined } from 'lucide-react'
import { toast } from 'sonner'
import type { ChartSpec } from '@/lib/types'
import { useWorkspaceStore } from '@/stores/workspace'
import { downloadDataUrl } from '../results/exporters'
import { ResultsTable } from '../results/ResultsTable'
import { ChartCanvas } from './ChartCanvas'
import { ChartControls } from './ChartControls'
import { deriveSpec, shapeData, specFits } from './chartModel'
import { KpiView } from './KpiView'
import './chart.css'

export function ChartPanel() {
  const result = useWorkspaceStore((s) => s.lastResult)
  const stored = useWorkspaceStore((s) => s.chartSpec)
  const setSpec = useWorkspaceStore((s) => s.setChartSpec)
  const ref = useRef<HTMLDivElement>(null)

  const spec = useMemo<ChartSpec | null>(() => {
    if (!result) return null
    return stored && specFits(stored, result) ? stored : deriveSpec(result)
  }, [stored, result])
  const data = useMemo(() => (result && spec ? shapeData(result, spec) : null), [result, spec])

  if (!result || !spec || !data) {
    return (
      <div className="rt-empty">
        <div className="rt-empty-ico"><ChartNoAxesCombined /></div>
        <p>Nothing to chart yet</p>
        <span className="eyebrow">run a query that returns rows</span>
      </div>
    )
  }

  const exportPng = () => {
    if (!ref.current) return
    const bg = getComputedStyle(document.documentElement).getPropertyValue('--card').trim() || '#0d0f14'
    toPng(ref.current, { pixelRatio: 2, backgroundColor: bg })
      .then((url) => downloadDataUrl('chart.png', url))
      .catch(() => toast.error('Could not export chart'))
  }

  return (
    <div className="ch-panel">
      <ChartControls spec={spec} result={result} onChange={(p) => setSpec({ ...spec, ...p })} onExport={exportPng} />
      <div className="ch-stage" ref={ref}>
        {spec.title && <h3 className="ch-title">{spec.title}</h3>}
        {spec.type === 'kpi' ? (
          <KpiView result={result} cols={spec.y.length ? spec.y : result.columns.slice(0, 1)} />
        ) : spec.type === 'table' ? (
          <ResultsTable result={result} page={0} pageSize={500} />
        ) : (
          <ChartCanvas spec={spec} data={data} />
        )}
      </div>
    </div>
  )
}
