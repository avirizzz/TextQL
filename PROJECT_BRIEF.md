# Project brief: "AskData" — Agentic Text-to-SQL PoC (LangChain + LangGraph)

You are the lead engineer and orchestrator for this project. Read this whole brief once, then follow the
"How to work" rules for every step. Do not start building until Phase 0 is done and I confirm.

---

## 1. Goal

Build a proof of concept of a production-style **text-to-SQL agent**: a business user asks a question in
plain English, the agent finds the right tables, writes SQL, validates it, fixes its own errors, runs it
safely (read-only), and returns an answer, a results table, a chart and the SQL it used.

The architecture is modelled on LinkedIn's internal "SQL Bot" (multi-agent text-to-SQL built on LangChain +
LangGraph): intent routing → table retrieval + LLM re-ranking → SQL generation → validators (existence checks +
EXPLAIN) → self-correction loop → execution → answer. It must be demo-able, measurable (eval harness) and safe.

---

## 2. Code to reuse from an existing repo

Source: https://github.com/avirizzz/Dirty_Data_Dancing (React 18 + TypeScript + Vite frontend, Express + sql.js
backend). It is my own repo, a DBMS learning IDE with **no LLM code**. A copy is cloned at
`reference/Dirty_Data_Dancing/` (gitignored, read-only reference). Reuse only the parts below. Detailed porting notes
(endpoints, line numbers, dependencies, known errors) are in `docs/REUSE_NOTES.md`; read that instead of the repo.

### Reuse (port into our `frontend/` or re-implement in Python)

| Source file | What it is | How we use it |
|---|---|---|
| `client/src/components/Diagram/ERDiagram.tsx` (+ `.css`) | ReactFlow + Dagre ER diagram (Chen + Crow's Foot), schema from `PRAGMA table_info` / `foreign_key_list` | Schema view. **Add:** highlight the tables/columns the agent selected for the current question. Crow's Foot mode only is fine. |
| `client/src/components/Editor/SqlEditor.tsx` (+ `.css`) | Monaco SQL editor, custom theme, Ctrl+Enter run | Show generated SQL; user can edit and re-run; "Fix with AI" and "Explain SQL" buttons. |
| `client/src/components/Results/ResultsTable.tsx` (+ `.css`) | Basic results grid for `{columns, values}` | Results view. **Add:** pagination, multiple result sets, row count, execution time. |
| `client/src/components/Import/ImportModal.tsx` + server `/api/import` logic | CSV/SQL file import into a table | Optional "upload your own CSV and query it" feature. Re-implement the server part in Python. |
| `client/src/components/Dashboard/Dashboard.tsx` | Multi-project dashboard | Optional: one workspace per connected database. |
| `client/src/store/useAppStore.ts` | Zustand store | Pattern for frontend state; rewrite for our API. |
| `server/server.ts` → `/api/schema` | Schema introspection via PRAGMA | Re-implement in Python with SQLAlchemy `inspect()` as the `get_schema` tool. |
| `server/server.ts` → `/api/explain` | `EXPLAIN QUERY PLAN` | Re-implement in Python as the `explain_sql` tool / cost check. |
| `mega_dataset.sql` | Tiny student DB (6 tables, ~5 KB) | Smoke tests only. Not the demo dataset. |

### Do NOT reuse
- Auth (`/api/auth/*`): passwords stored and compared in plain text, hard-coded mock tokens, unprotected routes.
- `/api/execute`: runs arbitrary SQL (DROP/DELETE allowed) with no limits; single global in-memory DB.
- Normalization, Transaction, Relational Algebra, Advanced Routine labs; `QueryVisualizer.tsx` (regex simulation).
- The repo has ~20 TypeScript errors and ~80 lint errors (`client/tsc_errors.txt`, `client/eslint_errors.txt`):
  fix errors in any file you port; do not port files you do not need.

---

## 3. Features

### Core (must have)
1. **Intent router**: new data question / follow-up / schema question / ambiguous (needs clarification) / off-topic.
2. **Table retrieval + re-ranking**: semantic search over table & column descriptions → LLM re-ranker narrows
   ~20 candidates to ≤7 tables, then picks columns.
3. **SQL generation**: short plan first, then SQL (structured output: `{plan, sql, tables_used, assumptions}`).
4. **Validation layer (deterministic code, not LLM)**: parses with sqlglot; read-only (only SELECT / WITH);
   tables & columns exist; EXPLAIN succeeds; estimated cost under threshold.
5. **Self-correction loop**: validation or execution errors go back to the generator (which may fetch more
   schema). Max 3 attempts, then a graceful failure message.
6. **Safe execution**: read-only DB connection, statement timeout, row cap (e.g. 1,000), all three enforced in code.
7. **Answer**: plain-English answer + results table + auto chart + the SQL.
8. **Conversation memory**: LangGraph checkpointer so follow-ups ("now only 2024", "split by region") work.

### Differentiators
9. **Clarifying questions** via LangGraph `interrupt` when the question is ambiguous.
10. **Approval for expensive queries** via `interrupt` when EXPLAIN shows full scans over large tables.
11. **Business glossary** (e.g. "active customer = ordered in last 90 days") retrieved into the prompt.
12. **Verified-query library**: question→SQL pairs marked correct by users become few-shot examples.
13. **Value grounding**: look up real distinct values so "South region" maps to `region = 'S'`.
14. **Result sanity check**: empty or suspicious results trigger a retry or an explanation.
15. **"Fix with AI"** and **"Explain this SQL"** buttons in the editor.
16. **Role-based table access**: per-user allowed tables enforced in retrieval and validation.
17. **Evaluation harness**: 50–100 benchmark questions with gold SQL; metrics = execution accuracy, table
    recall, hallucinated tables/columns, retries per question, latency (p50/p95), cost per question.
18. **Observability**: LangSmith tracing on every run; token + cost tracking stored per question.

### Stretch (only if time remains)
Multi-dialect via sqlglot transpile (SQLite ↔ Postgres), CSV upload, answer cache, schema re-index on change.

---

## 4. Agent tools (LangChain `@tool`s)

| Tool | Purpose |
|---|---|
| `search_tables(question, k)` | Vector search over table/column descriptions |
| `get_schema(tables)` | Columns, types, PK/FK, 3 sample rows |
| `get_column_values(table, column, hint)` | Distinct values for filter grounding |
| `lookup_glossary(term)` | Business definitions |
| `find_similar_queries(question, k)` | Verified question→SQL examples |
| `validate_sql(sql)` | sqlglot parse, read-only check, existence check (pure code) |
| `explain_sql(sql)` | Query plan + cost estimate |
| `run_sql(sql)` | Read-only execution with timeout + row cap |
| `make_chart(columns, rows, question)` | Returns a chart spec (type, x, y, series) |
| `ask_user(question)` | Wraps `interrupt` for clarification / approval |

---

## 5. Tech stack and layout

- **Backend**: Python 3.11+, LangGraph + LangChain (current 1.x APIs; use `langchain.agents.create_agent`
  where an agent loop is needed, explicit `StateGraph` for the main flow), FastAPI with SSE streaming,
  SQLAlchemy, sqlglot, Chroma (or pgvector), LangSmith. LLM provider configurable via env using
  `init_chat_model`; ask me which provider/key to use before Phase 3.
- **DB**: SQLite for the PoC (opened read-only via `file:...?mode=ro` URI), code written so Postgres works by
  changing the URL. Demo dataset: a synthetic sales/ops DB with 15–25 related tables and realistic volumes
  (generate with a seed script), plus `mega_dataset.sql` for smoke tests. Eval: our own question set, optionally
  a small subset of BIRD or Spider dev.
- **Frontend**: React + Vite + TypeScript, ported components from section 2 + a chat panel + chart (Recharts).
- **Memory**: LangGraph checkpointer (`SqliteSaver`), long-term store for verified queries/glossary.

```
askdata/
  CLAUDE.md                # short (<60 lines): commands, layout, rules. Loaded every session, keep it slim.
  docs/PLAN.md             # phase checklist with [ ] / [x], decisions log, task cards
  backend/
    app/agent/{state.py, graph.py, nodes/, prompts/}
    app/tools/             # the tools in section 4
    app/db/                # connections, read-only guard, introspection
    app/retrieval/         # indexing + search
    app/api/               # FastAPI routes + SSE
    evals/                 # questions.jsonl, runner, metrics, report
    tests/
  frontend/
  data/                    # seed scripts, generated DB (gitignored)
```

---

## 6. Work split: Claude Code + Codex (install the plugin first)

### Phase 0 setup (ask me to run these, then verify)
Tell me to run these in Claude Code (they are slash commands, I type them):
```
/plugin marketplace add openai/codex-plugin-cc
/plugin install codex@openai-codex
/reload-plugins
/codex:setup
```
Requirements: Node.js 18.18+ and a ChatGPT plan (Free works) or OpenAI API key. If setup cannot install Codex,
use `npm install -g @openai/codex`, then `!codex login`. Confirm that `codex:codex-rescue` appears in `/agents`.
**Do not enable the review gate** (`--enable-review-gate`): it can loop Claude and Codex and drain usage limits.

### Who does what

| Owner | Work | Why |
|---|---|---|
| **Claude (main session)** | Architecture, interfaces/contracts, `state.py`, `graph.py` and nodes (router, re-rank, generate, correct, interrupts), prompts, integration, final decisions | Highest reasoning load; needs full project context |
| **Claude subagent, cheap model (Haiku), read-only** | Exploring the Dirty_Data_Dancing repo and summarizing files before porting; grepping our codebase | Keeps raw file contents out of the main context |
| **Codex via `codex:codex-rescue`** (`--background`; `--effort low` for boilerplate, `medium` for logic) | Seed DB generator, `app/db/*` and the tool implementations, retrieval indexing, FastAPI routes + SSE, porting React components, eval runner + metrics, unit tests | Well-specified, self-contained tasks with clear acceptance tests |
| **Codex review** (I run it) | `/codex:review --background` at the end of each phase; `/codex:adversarial-review --background` only for the read-only guard, permissions and SQL validation | Independent second opinion; adversarial only where hidden assumptions are risky |

### Task card format (use for every delegated task; save cards in `docs/PLAN.md`)
```
TASK <id>: <title>
Goal: <one sentence>
Files you may create/edit: <explicit list>   (nothing else; no two parallel tasks share files)
Interface contract: <function signatures / Pydantic models / API schema>
Acceptance: <exact command, e.g. `pytest backend/tests/test_validate_sql.py -q` passes>
Out of scope: <list>
Context: only the files listed above + the contract. Do not read the rest of the repo.
```

### Phases (one phase per session; stop and summarize at the end of each)
| Phase | Deliverable | Owner |
|---|---|---|
| 0 | Plugin installed, scaffold, `CLAUDE.md`, `docs/PLAN.md`, repo-exploration summary | Claude + Haiku subagent |
| 1 | Seed DB + introspection + `validate_sql` / `explain_sql` / `run_sql` with read-only guard + tests (include attempts like `DROP`, `; DELETE`, `ATTACH`, `PRAGMA writable_schema`) | Codex builds → adversarial review |
| 2 | Retrieval: table/column descriptions, glossary, verified queries, column values; `search_tables` etc. + tests | Codex |
| 3 | LangGraph core: state, router, retrieve→re-rank, generate, validate, correct loop (max 3), execute, sanity check, answer, interrupts, checkpointer | Claude |
| 4 | FastAPI + SSE streaming of node-by-node progress; endpoints for ask, resume (interrupt), fix, explain, schema | Codex |
| 5 | Frontend: port ER diagram, editor, results table, import; chat panel; table highlighting; charts | Codex ports → Claude integrates |
| 6 | Eval harness: 50–100 questions (easy/medium/hard, joins, aggregations, ambiguous), runner, metrics report, LangSmith | Codex builds runner; Claude writes/reviews questions |
| 7 | README with architecture diagram, metrics table, demo script, known limitations | Claude |

Run Codex tasks in parallel only when their file lists do not overlap. Commit after each accepted task
(`feat(<phase>): <task>`), so any task can be reverted on its own.

---

## 7. How to work: token and usage efficiency (follow strictly)

1. **Plan in files, not in chat.** Keep `docs/PLAN.md` as the single source of truth. A new session reads
   `CLAUDE.md` + the current phase in `PLAN.md` only, not the whole history.
2. **Read narrowly.** Use grep / line ranges; never read whole large files (ERDiagram.tsx is ~1,100 lines,
   server.ts ~1,500). Repo exploration goes to the Haiku subagent, which returns a ≤200-word summary.
3. **Small outputs.** Run tests with `-q`, tail logs (`| tail -30`), never paste full datasets or large JSON.
4. **Delegate with tight context.** Codex gets a task card, not the brief. Specify `--effort low` for
   boilerplate. Check results with `/codex:result`; don't re-explain the task.
5. **One review per phase**, run in the background. No review gate, no review-of-the-review loops. Fix
   findings in one batch.
6. **Compact at phase boundaries.** Before ending a phase: update `PLAN.md`, then I run `/compact`.
7. **Use the right model for the job.** Main session for design/graph work; Haiku subagents for searching
   and summarizing; Codex for implementation. Don't use the main session to write boilerplate.
8. **In the app itself:** cache schema/description embeddings, cap retries at 3, cap tokens per LLM call,
   send only re-ranked tables (≤7) to the generator, use a cheaper model for routing/re-ranking and a
   stronger one for SQL generation, and log tokens + cost per question.
9. **Stop and ask** before: adding dependencies beyond section 5, changing the architecture, or anything that
   would exceed one phase of work in a session.

---

## 8. Definition of done
- `make dev` (or two documented commands) starts backend + frontend.
- A user can ask, get clarified, approve an expensive query, follow up, edit SQL, Fix with AI, Explain SQL.
- No write statement can reach the database (tests prove it); timeouts and row caps work.
- Eval report shows execution accuracy, table recall, hallucination rate, retries, p50/p95 latency, cost/question.
- README contains the architecture diagram, metrics and a 5-minute demo script.

**Current status:** Phase 0 is partly done. The folder layout, `CLAUDE.md`, `docs/PLAN.md` (with Phase 1 task
cards) and `docs/REUSE_NOTES.md` already exist, and the reference repo is cloned. **Start by reading `docs/PLAN.md`.**
Then tell me the plugin commands to run. After I confirm `/codex:setup` passed and `codex:codex-rescue` shows in
`/agents`, set up the Python environment (`backend/pyproject.toml`) and the frontend Vite app, `git init` + first
commit, tick Phase 0 in `PLAN.md`, and stop with a short summary. Do not start Phase 1 until I say so.
