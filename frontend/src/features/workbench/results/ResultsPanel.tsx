// Results tab: history pills, grid, empty / error / write states.
import { useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { Database, NotePencil, Table, WarningCircle } from '@phosphor-icons/react'
import { useWorkspaceStore } from '@/stores/workspace'
import { ResultsFooter } from './ResultsFooter'
import { ResultsTable } from './ResultsTable'
import './results.css'

export function ResultsPanel() {
  const result = useWorkspaceStore((s) => s.lastResult)
  const write = useWorkspaceStore((s) => s.lastWrite)
  const error = useWorkspaceStore((s) => s.lastError)
  const history = useWorkspaceStore((s) => s.resultHistory)
  const activeId = useWorkspaceStore((s) => s.activeResultId)
  const select = useWorkspaceStore((s) => s.selectResult)
  const setTab = useWorkspaceStore((s) => s.setWorkbenchTab)
  const [pageSize, setPageSize] = useState(50)
  const [page, setPage] = useState(0)

  const maxPage = result ? Math.max(0, Math.ceil(result.rows.length / pageSize) - 1) : 0
  const cur = Math.min(page, maxPage)

  const pick = (id: number) => {
    setPage(0)
    select(id)
  }

  return (
    <div className="rt-panel">
      {history.length > 0 && (
        <div className="rt-history" role="tablist" aria-label="Result history">
          <span className="eyebrow">history</span>
          {history.map((h, i) => (
            <button
              key={h.id} role="tab" aria-selected={h.id === activeId} className="rt-pill"
              data-active={h.id === activeId || undefined} onClick={() => pick(h.id)} title={h.sql}
            >
              <span className="num">#{history.length - i}</span>
              <span className="num rt-pill-meta">{h.result.row_count}r</span>
            </button>
          ))}
        </div>
      )}
      {error && (
        <div className="rt-error" role="alert">
          <WarningCircle />
          <div>
            <b>Query failed</b>
            <pre className="mono">{error}</pre>
            <button className="rt-link" onClick={() => setTab('sql')}>Back to editor · use Fix with AI</button>
          </div>
        </div>
      )}
      {write && (
        <div className="rt-write">
          <NotePencil />
          <span><b className="num">{write.rows_affected}</b> rows affected across <b className="num">{write.statements}</b> statement(s)</span>
          <span className="num text-muted-foreground">{write.elapsed_ms.toFixed(1)} ms</span>
        </div>
      )}
      <AnimatePresence mode="wait">
        {result ? (
          <motion.div
            key={activeId} className="rt-main"
            initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.16 }}
          >
            {result.rows.length === 0 ? (
              <Empty icon={<Table />} title="Query returned no rows" hint={`${result.columns.length} columns · ${result.elapsed_ms.toFixed(1)} ms`} />
            ) : (
              <ResultsTable result={result} page={cur} pageSize={pageSize} />
            )}
            <ResultsFooter
              result={result} page={cur} pageSize={pageSize} onPage={setPage}
              onPageSize={(n) => { setPageSize(n); setPage(0) }}
            />
          </motion.div>
        ) : (
          !error && !write && <Empty icon={<Database />} title="No results yet" hint="Run a query in the SQL tab or ask the agent." />
        )}
      </AnimatePresence>
    </div>
  )
}

function Empty({ icon, title, hint }: { icon: React.ReactNode; title: string; hint: string }) {
  return (
    <div className="rt-empty">
      <div className="rt-empty-ico">{icon}</div>
      <p>{title}</p>
      <span className="eyebrow">{hint}</span>
    </div>
  )
}
