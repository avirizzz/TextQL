// The pipeline board: each component lights up as the replay reaches it.
import { STAGES, stageOf } from './stages'
import type { Step } from './types'

interface Props { steps: Step[]; idx: number }

export function Pipeline({ steps, idx }: Props) {
  const seen = steps.slice(0, idx + 1)
  const current = idx >= 0 ? stageOf(steps[idx].component) : ''
  const visited = new Set(seen.map((s) => stageOf(s.component)))
  const nodes = [...new Set(steps.filter((s) => s.kind === 'node_start').map((s) => s.label))]
  const openNode = [...seen].reverse().find((s) => s.kind === 'node_start' || s.kind === 'node_end')
  const activeNode = openNode?.kind === 'node_start' ? openNode.label : ''
  const doneNodes = new Set(seen.filter((s) => s.kind === 'node_end').map((s) => s.label))
  const llmCalls = seen.filter((s) => s.kind === 'llm_start').length
  const tokens = seen.filter((s) => s.kind === 'llm_end')
    .reduce((n, s) => n + Number(s.detail.tokens_in ?? 0) + Number(s.detail.tokens_out ?? 0), 0)

  return (
    <section className="board" aria-label="Pipeline">
      <div className="board-user">
        <span className="dot" /> <b>You</b> <span className="muted">chat · terminal</span>
      </div>
      <div className="board-grid">
        {STAGES.map((st, i) => (
          <article key={st.id} className="stage" data-state={st.id === current ? 'active' : visited.has(st.id) ? 'done' : 'idle'}
            data-id={st.id}>
            <header><span className="num">{String(i + 1).padStart(2, '0')}</span> {st.title}</header>
            <p className="tech">{st.tech}</p>
            <p className="what">{st.what}</p>
            {st.id === 'langgraph' && nodes.length > 0 && (
              <ol className="nodes">
                {nodes.map((n) => (
                  <li key={n} data-state={n === activeNode ? 'active' : doneNodes.has(n) ? 'done' : 'idle'}>{n}</li>
                ))}
              </ol>
            )}
            {st.id === 'llm' && <p className="meter">{llmCalls} calls · {tokens.toLocaleString()} tokens</p>}
          </article>
        ))}
      </div>
    </section>
  )
}
