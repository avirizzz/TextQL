# TextQL agent design (task B3a)

> **Original design, not a description of the running code.** The live graph is `backend/app/agent/operation_graph.py`;
> see "How the agent works" in the [README](../README.md). Parallel `Send` fan-out is not used (split parts run in turn).
> Not built: the reflect node, history summarisation, the answer grounding check and the LLM cache.

Supervisor graph (LangGraph `StateGraph`, async) with specialist sub-agents. Checkpointer: `AsyncSqliteSaver`
(`settings.checkpoint_db`). Long-term memory: `MemoryService` (§3). All LLM calls go through `app/agent/llm.py`.

```
START → ingest → router ─┬─ clarify (interrupt) ──────────────→ router
                         ├─ schema_agent ───────────────────────→ answer
                         ├─ decompose → [Send × N] sql_agent ──→ synthesize → answer
                         ├─ sql_agent ─────────────────────────→ answer
                         ├─ sandbox_agent (writes, interrupt) ─→ answer
                         ├─ research_agent (create_agent+tools)→ answer
                         └─ chat (smalltalk / memory ops / off-topic refusal) → finalize
answer → reflect → finalize → END
sql_agent subgraph: retrieve(parallel gather) → rerank → ground_values → generate → validate
   validate ✗ (attempt<3) → generate (with errors)      validate ✗ (attempt=3) → fail
   validate ✓ → cost_check → [approve_query interrupt if requires_approval] → execute
   execute ✗ → generate (attempt<3)   execute ✓ → sanity → (suspicious & attempt<3 → generate) → out
```

## State (`state.py`, TypedDict + reducers)
messages (add_messages), user (dict UserCtx), datasource_id, question, intent, confidence, subtasks,
retrieved {tables, glossary, examples, episodes, procedures, facts}, selected_tables, selected_columns,
value_hints, draft {plan, sql, tables_used, assumptions, confidence}, attempts, errors (list), validation, plan_result,
result (QueryResult dict), write (WriteResult dict), chart, answer {text, confidence, caveats, sources, followups},
sub_results (operator.add, for parallel Send), usage (merge reducer), trace (operator.add), run_id, status.
Keep row payloads in state small: ≤200 rows stored; full result is streamed as an event.

## Nodes (each file ≤250 lines in `nodes/`)
- ingest: `clean_user_text`, `scan_text` (+ optional Groq Prompt Guard via `settings.prompt_guard_model`) → high
  score: refuse politely, audit. Loads prefs, facts, procedures; attachments: audio already text; image →
  `describe_image`; document → `extract_text` (wrapped untrusted). Context management: keep last 8 turns verbatim,
  summarize older turns into one system note with the cheap model (cached), cap total prompt tokens.
- router (cheap, structured `RouteDecision{intent, needs_decomposition, confidence, clarifying_question, options,
  reason, memory_ops}`): intents data_question | follow_up | schema_question | sandbox_write | research |
  smalltalk | off_topic | ambiguous | remember. Low confidence (<0.55) or ambiguous → clarify.
- clarify: `interrupt({"kind": "clarify", "question", "options"})`; resume answer appended to question.
- decompose (strong, structured `Decomposition{subtasks:[{id, question}]}` ≤4) → `Send("sql_agent", ...)` in
  parallel; synthesize merges sub_results.
- retrieve: `asyncio.gather` over search_tables(k=20), glossary, similar queries, episodes, procedures, facts.
- rerank (cheap, structured `TableSelection{tables:[{name, reason, columns}]}` ≤ settings.max_tables, names checked
  against schema, unknown dropped); schema text for selected tables only, compact DDL-like format with descriptions,
  FK lines, 3 sample rows (PII masked) — never full schema.
- ground_values: for string filter candidates (quoted words / proper nouns / codes) look up distinct values of
  low-cardinality text columns in selected tables; map to codes (e.g. "South" → `region_code = 'S'`).
- generate (strong, structured `SqlDraft{plan: list[str], sql, tables_used, assumptions, confidence}`); prompt
  includes dialect, glossary, ≤3 examples, procedures, prior errors with failing SQL; retries escalate:
  attempt 2 adds FK neighbours, attempt 3 switches to fallback model (adaptability).
- validate: `validate_sql` (deterministic). cost_check: `explain_sql`; `requires_approval` → interrupt approve_query.
- execute: `run_sql` in `asyncio.to_thread`; errors → generate. sanity: empty result / all-NULL / absurd magnitude /
  row cap hit → note + one retry if the plan likely mis-filtered, else caveat.
- schema_agent: answers from introspection + docs (no SQL), highlights tables.
- sandbox_agent: only when datasource kind == sandbox and user.can_write; strong model writes DDL/DML
  (`WriteDraft{sql, summary, destructive}`), `validate_sql(mode="write")`, snapshot before apply, interrupt
  approve_write (user may edit SQL; edited SQL re-validated), `execute_write`, `registry.invalidate`, reindex.
  On primary DBs: refuse + offer "clone into a sandbox". Can run shell commands via ShellSession.run_command
  ("ssh" requests) and emits `shell` events {command, output}.
- research_agent: `langchain.agents.create_agent(model, tools=build_tools(ctx), system_prompt=...)` with
  recursion limit 12; tools selected by the model (web_search, fetch_page, run_sql, compute, make_chart...).
- answer (strong, streamed tokens): grounded only in result rows (≤50 rows + aggregates passed), states
  assumptions, confidence, 2–3 follow-up suggestions (proactive), anomaly notes. Grounding check (deterministic):
  numbers in answer must appear in results/derivable (sum/avg/count) else one regeneration then caveat.
  Chart via `make_chart` honoring prefs.chart_preference. Personalized verbosity + custom_instructions.
- reflect: record Episode, finish_run (tokens, cost, latency, retries, models, status), audit; "remember X" →
  remember_fact. Termination: recursion_limit 40, token budget `settings.run_token_budget`, max 3 retries.

## LLM layer (`llm.py`)
`ModelRouter(settings, factory=init_chat_model)`: `.for_purpose(p)` p ∈ route|rerank|generate|answer|summarize|
decompose|research → model per tier, `temperature=0`, `max_tokens=settings.llm_max_tokens`,
`.with_retry(stop_after_attempt=2)` + `.with_fallbacks([fallback])`. Structured output via
`with_structured_output(Model, method="json_schema" if supported else "function_calling")`, parse failure → one
repair attempt. Usage tracked by a callback handler (tokens from `usage_metadata`, cost from a price table in
llm.py), emitted as `usage` events. LLM cache: `set_llm_cache(SQLiteCache(settings.llm_cache_db))` for temp-0
calls. No key → `LLMUnavailable`; service degrades to manual mode.

## Service (`service.py`)
Wraps the compiled graph. `astream` maps `graph.astream(..., stream_mode=["updates", "custom", "messages"])` to
`AgentEvent`s (nodes use `get_stream_writer()` for custom events: tables, sql, validation, result, chart, shell,
plan). Interrupts surface as `interrupt` events (`__interrupt__` in updates) and status `interrupted`; resume via
`Command(resume=payload)`. Cancellation: `asyncio.CancelledError` propagates; finalize run status `cancelled`.
Every run: `start_run`/`finish_run`, audit `agent.run`. Thread titles auto-set from the first question.
