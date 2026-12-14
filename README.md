# TextQL

Ask your data in plain English. TextQL finds the right tables, writes SQL, checks it with deterministic code,
fixes its own mistakes, runs it read-only, and shows the answer, a chart, the SQL, and **where it all lives on a
diagram of your database**.

- **See your database.** The schema diagram is always open: a plain-language *Simple* view for non-technical
  people and a full *ER* view. Click a table or specific fields, then ask about exactly those.
- **The agent points.** For any question it highlights the tables it used; for a change request it shows what
  would be added, removed or altered, before anything happens.
- **Safe by construction.** Primary databases are read-only (read-only connection, SQLite authorizer, sqlglot
  check, timeout, row cap). Writes happen only in isolated **Sandboxes**, and each one needs your approval.
- **Sandboxes.** Create a scratch database from a template (including an editable starter), clone one, or import
  `.sql` / `.sqlite` / `.csv` / `.xlsx`. Snapshots let you roll back.
- **SSH into a database (simulated).** A terminal tab behaves like an SSH + psql session; the agent can run
  commands there too. It is a sandboxed simulation, never a real SSH server.
- **From requirements to a database.** Paste or upload project requirements; the agent proposes a schema on
  the diagram, answers follow-ups, and creates the database (with sample rows) once you approve.
- **Any operation, with your permission.** In chat or the SSH console the agent can query, update, and change
  structure (CREATE/ALTER/DROP); nothing runs until you approve (passkey in chat, `yes` in the terminal).
- **Studio (behind the scenes).** `http://localhost:5173/studio.html` replays any recorded request through
  the pipeline: LangGraph nodes, LLM calls (model, tokens, timing), retrieval, SQL guard, approvals, database.
- **Dialects.** SQLite executes. Generated SQL can be transpiled to Postgres/MySQL and, with the optional
  containers, tested with a live `EXPLAIN`.

## Architecture

```mermaid
flowchart LR
  UI[React UI<br/>chat · diagram · SQL workbench · terminal] -- SSE / REST / WS --> API[FastAPI<br/>auth · CSRF · RBAC · audit]
  API --> AG[LangGraph agent<br/>ingest → route → prepare → approve → execute → answer]
  AG --> LLM[Groq via init_chat_model<br/>cheap · strong · fallback]
  AG --> RET[Retrieval<br/>BM25 + Chroma · glossary · verified SQL]
  AG --> G[SQL guard<br/>sqlglot · read-only · timeout · row cap]
  G --> DB[(Primary DBs<br/>read-only)]
  G --> SBX[(Sandboxes<br/>approved writes + snapshots)]
  AG --> MEM[(Checkpoints · memory · app store)]
```

Layout: `backend/app/{agent,api,db,tools,retrieval,memory,security,store,shell,workspaces}`, `backend/evals`,
`frontend/src/{features,components,stores,lib}`, `data/` (seed scripts, templates). Interfaces: `docs/CONTRACTS.md`.
Capability coverage: `docs/CAPABILITIES.md`.

## Run it

```bash
make setup            # Python 3.12 venv (uv), npm install, backend/.env, seed databases
# edit backend/.env: GROQ_API_KEY=...   (and optionally ADMIN_PASSWORD, 10+ characters)
make dev              # backend :8000 + frontend :5173
```

Open http://localhost:5173 and sign in as `admin`. If `ADMIN_PASSWORD` is empty, a password is generated and
printed once in the backend terminal on first start. Without a Groq key the app runs in manual mode (SQL editor,
diagram, terminal, sandboxes; no AI answers).

Other commands: `make test` · `make evals` (live, uses your Groq key) · `make evals-offline` ·
`make dialects-up` (optional Postgres/MySQL; then set `POSTGRES_TEST_URL` / `MYSQL_TEST_URL`).

## Demo material

`docs/demo/DEMO_PROMPTS.md` (copy-paste prompts for chat, SSH and the Studio) and
`docs/demo/greenleaf_clinic_requirements.md` (a requirements document to upload).

## 5-minute demo

1. **See it.** Log in; the diagram is already open. Flip **Simple ↔ ER**.
2. **Ask.** Click the *Employees* card, then type "who joined this year?". The chat shows the plan, the SQL, a
   validation badge, results and a chart, and the diagram highlights the tables used.
3. **Self-correction.** Open *Agent trace* to see retries and validation per attempt.
4. **Edit & fix.** Open the SQL editor, break the query, press *Fix with AI*, then *Explain*.
5. **Sandbox.** Sandboxes → create from *Starter*. Ask "add a loyalty_points column to customers": the diagram
   shows the exact change; approve it; restore from the snapshot.
6. **SSH.** Terminal tab → `ssh admin@<sandbox>`, run `.tables`, `SELECT …;`, `snapshot`.
7. **Prove it's safe.** Try `DROP TABLE` on the retail database: refused. Check *Observability → Audit*.

## Evaluation

60 questions against the retail database (`backend/evals/questions.jsonl`): execution accuracy by result match,
table recall, hallucinated tables/columns, retries, latency, tokens, cost. Latest results: `backend/evals/reports/latest.md`.

First live run (Groq `gpt-oss-120b`, 60 questions, 2026-12-14):

| metric | result |
|---|---|
| execution accuracy | 41.7% (easy 77%, medium 50%, hard 29%) |
| table recall | 90.8% |
| avg retries | 0.0 |
| latency p50 / p95 | 20 s / 33 s (shared Groq rate limit; not a clean latency number) |
| cost | $0.035 total (~$0.0006 / question) |

Main failure: coded values. The agent writes `status = 'fulfilled'` where the data stores `'D'`, so queries run but
return 0; value grounding and a result-sanity retry are the next fixes (see `docs/HANDOFF.md`).

## Known limitations

Single-node (SQLite app store). Memory, preferences and attachments are stored/served but not yet used by the
agent. Multi-part questions are not decomposed in parallel. Postgres/MySQL live tests need the optional
containers. See `docs/HANDOFF.md` for the full list.
