// Mini result table (first 5 rows) + shortcuts to the workbench result / chart tabs.
import { ArrowSquareOut, ChartBar, Table } from '@phosphor-icons/react'
import type { Cell, ChartSpec, ResultData } from '@/lib/types'
import { useWorkspaceStore } from '@/stores/workspace'
import { fmtMs } from '../format'

const show = (c: Cell) => (c == null ? 'NULL' : typeof c === 'number' ? c.toLocaleString() : String(c))

export function ResultPreview({ r }: { r: ResultData }) {
  const ws = useWorkspaceStore.getState
  const rows = r.rows.slice(0, 5)
  const open = (tab: 'results' | 'chart') => {
    ws().setLastResult({
      columns: r.columns, rows: r.rows, row_count: r.row_count, truncated: r.truncated, elapsed_ms: r.elapsed_ms,
    })
    ws().setWorkbenchTab(tab)
  }
  return (
    <div className="result-prev">
      <div className="result-prev-head">
        <Table className="size-3.5 text-primary" />
        <span className="eyebrow">Result</span>
        <span className="chip num">{r.row_count.toLocaleString()} rows{r.truncated ? '+' : ''}</span>
        <span className="chip num">{fmtMs(r.elapsed_ms)}</span>
        <span className="grow" />
        <button type="button" className="sql-act sql-act-text" onClick={() => open('chart')}>
          <ChartBar className="size-3" /> Chart
        </button>
        <button type="button" className="sql-act sql-act-text" onClick={() => open('results')}>
          Results <ArrowSquareOut className="size-3" />
        </button>
      </div>
      {r.columns.length > 0 && (
        <div className="result-scroll">
          <table className="result-table">
            <thead>
              <tr>{r.columns.map((c) => <th key={c}>{c}</th>)}</tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={i}>
                  {row.map((c, j) => (
                    <td key={j} data-num={typeof c === 'number'} data-null={c == null}>{show(c)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {r.row_count > rows.length && <div className="result-more num">+ {(r.row_count - rows.length).toLocaleString()} more rows</div>}
    </div>
  )
}

export function ChartHint({ spec }: { spec: ChartSpec }) {
  return (
    <button type="button" className="chart-hint" onClick={() => useWorkspaceStore.getState().setWorkbenchTab('chart')}>
      <ChartBar className="size-4 text-primary" />
      <span>{spec.title || `${spec.type} chart`}</span>
      <span className="chip">{spec.type}</span>
      <ArrowSquareOut className="ml-auto size-3 text-muted-foreground" />
    </button>
  )
}
