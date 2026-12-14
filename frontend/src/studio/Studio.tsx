// TextQL Studio: pick a recorded request and replay how it travelled through the pipeline.
import { useCallback, useEffect, useState } from 'react'
import { Pipeline } from './Pipeline'
import { StepDetail } from './StepDetail'
import { StepLog } from './StepLog'
import { getTrace, listTraces, type Trace, type TraceSummary } from './types'
import { useReplay } from './useReplay'

const SPEEDS = [0.5, 1, 2, 4]
const EMPTY: Trace['steps'] = []

export function Studio() {
  const [runs, setRuns] = useState<TraceSummary[]>([])
  const [trace, setTrace] = useState<Trace | null>(null)
  const [error, setError] = useState('')
  const [live, setLive] = useState(false)
  const steps = trace?.steps ?? EMPTY
  const r = useReplay(steps)

  const open = useCallback(async (id: string) => {
    try { setTrace(await getTrace(id)) } catch (e) { setError((e as Error).message) }
  }, [])

  const refresh = useCallback(async () => {
    try {
      const list = await listTraces()
      setRuns(list)
      setError('')
      return list
    } catch (e) {
      setError((e as Error).message)
      return []
    }
  }, [])

  useEffect(() => {  // first load
    let alive = true
    listTraces().then((list) => alive && setRuns(list)).catch((e: Error) => alive && setError(e.message))
    return () => { alive = false }
  }, [])
  useEffect(() => {  // live mode: open each new run as it is recorded
    if (!live) return
    const timer = window.setInterval(async () => {
      const list = await refresh()
      if (list[0] && list[0].run_id !== trace?.run_id) void open(list[0].run_id)
    }, 3000)
    return () => window.clearInterval(timer)
  }, [live, refresh, open, trace?.run_id])

  return (
    <div className="studio">
      <header className="top">
        <div className="brand"><span className="logo">&gt;_</span> TextQL <b>Studio</b> <span className="muted">behind the scenes</span></div>
        <div className="top-actions">
          <label className="live"><input type="checkbox" checked={live} onChange={(e) => setLive(e.target.checked)} /> follow new runs</label>
          <button type="button" onClick={() => void refresh()}>Refresh</button>
          <a href="/">Back to app</a>
        </div>
      </header>

      {error === 'auth' ? (
        <p className="notice">Sign in to TextQL as an admin first (<a href="/login">open login</a>), then reload this page.</p>
      ) : error ? <p className="notice">Could not load runs: {error}</p> : null}

      <div className="body">
        <aside className="runs">
          <p className="eyebrow">Recorded requests</p>
          {runs.length === 0 && <p className="muted small">Ask something in the app; each request is recorded here.</p>}
          <ul>
            {runs.map((run) => (
              <li key={run.run_id}>
                <button type="button" data-on={run.run_id === trace?.run_id || undefined} onClick={() => void open(run.run_id)}>
                  <span className="q">{run.question || '(no text)'}</span>
                  <span className="meta">{run.status} · {(run.duration_ms / 1000).toFixed(1)}s · {run.steps} steps</span>
                </button>
              </li>
            ))}
          </ul>
        </aside>

        <main className="main">
          {trace ? (
            <>
              <div className="request">
                <p className="eyebrow">Request · {trace.datasource_id} · {trace.user}</p>
                <h1>{trace.question}</h1>
              </div>
              <div className="controls">
                <button type="button" className="primary" onClick={r.playing ? r.pause : r.play}>{r.playing ? 'Pause' : 'Play'}</button>
                <button type="button" onClick={r.restart}>Restart</button>
                <input type="range" min={-1} max={steps.length - 1} value={r.idx} aria-label="Scrub replay"
                  onChange={(e) => r.seek(Number(e.target.value))} />
                <span className="pos">{r.idx + 1}/{steps.length}</span>
                {SPEEDS.map((s) => (
                  <button key={s} type="button" data-on={s === r.speed || undefined} onClick={() => r.setSpeed(s)}>{s}×</button>
                ))}
              </div>
              <Pipeline steps={steps} idx={r.idx} />
              <div className="split">
                <StepLog steps={steps} idx={r.idx} onSeek={r.seek} />
                <StepDetail step={steps[r.idx]} />
              </div>
            </>
          ) : (
            <div className="hero">
              <h1>See how a question becomes SQL.</h1>
              <p>Pick a recorded request on the left, then press Play. Every LangGraph node, LLM call, retrieval, SQL-guard
                check, approval and database step lights up in order, with its real timing.</p>
            </div>
          )}
        </main>
      </div>
    </div>
  )
}
