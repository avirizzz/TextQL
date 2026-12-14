// The pipeline components shown in the Studio, in request order, with what each one does.
export interface Stage { id: string; title: string; tech: string; what: string }

export const STAGES: Stage[] = [
  { id: 'api', title: 'API', tech: 'FastAPI · SSE', what: 'Authenticates the user, opens a streamed run' },
  { id: 'langgraph', title: 'Agent graph', tech: 'LangGraph', what: 'Runs nodes in order and keeps checkpointed state' },
  { id: 'llm', title: 'Language model', tech: 'LangChain · Groq', what: 'Routes intent, drafts SQL, explains results' },
  { id: 'retriever', title: 'Retriever', tech: 'BM25 + Chroma', what: 'Finds the tables that matter for the question' },
  { id: 'guard', title: 'SQL guard', tech: 'sqlglot', what: 'Deterministic checks: read-only, known tables, real values' },
  { id: 'schema_diff', title: 'Schema diff', tech: 'tool', what: 'Explains exactly what a change will do' },
  { id: 'human', title: 'Human approval', tech: 'LangGraph interrupt', what: 'Pauses the graph until you approve' },
  { id: 'database', title: 'Database', tech: 'SQLite', what: 'Runs the validated SQL with timeout and row cap' },
  { id: 'tools', title: 'Tools', tech: 'charts · SSH', what: 'Charts, terminal replays and helpers' },
  { id: 'answer', title: 'Answer', tech: 'stream to UI', what: 'Grounded answer, SQL and cost back to the chat' },
]

export const KIND_LABEL: Record<string, string> = {
  node_start: 'node started', node_end: 'node finished', llm_start: 'LLM call', llm_end: 'LLM reply',
  llm_error: 'LLM error', tool_start: 'tool call', tool_end: 'tool result', event: 'event',
}

/** Which stage box a step lights up. */
export function stageOf(component: string): string {
  if (component === 'ssh') return 'tools'
  if (component === 'observability' || component === 'error') return 'answer'
  return component
}
