<div align="center">

<img src="docs/assets/banner.svg" alt="TextQL: agentic text-to-SQL with deterministic guardrails" width="100%">

<br>

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white)
![React](https://img.shields.io/badge/React_19-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)

![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL_workspaces-4479A1?style=flat-square&logo=mysql&logoColor=white)
![sqlglot](https://img.shields.io/badge/SQL_guard-sqlglot_AST-8A2BE2?style=flat-square)
![Retrieval](https://img.shields.io/badge/Retrieval-BM25_%2B_Pinecone-0F9D58?style=flat-square)
![Groq](https://img.shields.io/badge/LLM-Groq-F55036?style=flat-square)
![MCP](https://img.shields.io/badge/MCP_server-11_tools-111111?style=flat-square)
![License](https://img.shields.io/badge/License-All_Rights_Reserved-B00020?style=flat-square)

**[How it works](#how-the-agent-works)** · **[Architecture](#architecture)** · **[Safety](#safety-model)** · **[Tools](#tools)** · **[Quick start](#quick-start)** · **[Evaluation](#evaluation)**

</div>

---

## What it is

TextQL turns a question in plain English into SQL, validates that SQL with code, runs it, and shows the rows, a chart,
the query and **where the data lives on a diagram of your database**. It can also change data and schemas, but only
after a person approves the exact statement.

> **The design rule:** a language model may *propose* SQL. It never *authorizes* it. Parsing, permissions, limits,
> approvals and execution are all ordinary, testable code.

<table>
<tr>
<td width="33%" valign="top">

### 🔎 Ask
Hybrid retrieval picks at most 7 tables. Drafts are checked against the schema and real column values, with up to
3 self-correcting attempts.

</td>
<td width="33%" valign="top">

### 🛠️ Change
Data edits and DDL are previewed on the diagram, approved by a human, snapshotted, then applied.

</td>
<td width="33%" valign="top">

### 🏗️ Design
Upload requirements, review a proposed schema, ask follow-ups, then create the database.

</td>
</tr>
<tr>
<td valign="top">

### 💻 Terminal
One SQL console, two ways in: the web terminal, or a real SSH server on localhost (`ssh -p 2222 admin@localhost`).

</td>
<td valign="top">

### 🔌 MCP
Other AI clients can query through the same guard. Their writes are proposals only.

</td>
<td valign="top">

### 🎬 Studio
Replay any recorded request: graph nodes, model calls, guard verdicts, database, approvals.

</td>
</tr>
</table>

---

## Architecture

```mermaid
flowchart TB
    subgraph CLIENTS["Clients"]
        direction LR
        REACT["React app<br/>chat · ER diagram · Monaco · xterm"]
        SSHC["ssh client"]
        STUDIO["Studio<br/>pipeline replay"]
        STREAM["Streamlit app<br/>HTTP only"]
        EXT["External AI clients<br/>MCP"]
    end

    subgraph EDGE["Edge"]
        direction LR
        MW["ASGI middleware<br/>security headers · CORS · GZip<br/>rate limit · body limit"]
        AUTH["JWT session · CSRF<br/>RBAC · table ACL"]
        API["FastAPI<br/>REST · SSE · WebSocket"]
        SSHD["SSH console<br/>asyncssh · loopback only"]
        MCP["MCP server<br/>stdio · HTTP + bearer token<br/>identity capped at viewer"]
    end

    subgraph RUNTIME["Agent runtime"]
        direction LR
        GRAPH["LangGraph StateGraph<br/>15 nodes · 3 interrupt kinds"]
        ROUTER["ModelRouter<br/>cheap · strong · fallback<br/>token budget · cost"]
        RET["Retriever<br/>BM25 + vectors, RRF<br/>FK neighbour boost"]
        GROUND["Grounding<br/>docs · value hints<br/>verified examples"]
        TRACE["TraceRecorder<br/>+ usage tracker"]
    end

    subgraph SAFETY["Deterministic safety layer"]
        direction LR
        GUARD["sqlglot AST guard"]
        LIMITS["SQLite authorizer<br/>deadline · row cap"]
        APPROVE["Approvals<br/>single-use passkeys"]
        PII["PII masking"]
    end

    subgraph DATA["Data"]
        direction LR
        PRIMARY[("Primary DBs<br/>read-only")]
        SBX[("Workspaces<br/>SQLite or MySQL<br/>+ snapshots")]
        APPDB[("App DB<br/>users · runs · hash-chained audit")]
        CKPT[("Checkpoints")]
    end

    REACT & STREAM & STUDIO --> MW --> AUTH --> API
    EXT --> MCP
    SSHC --> SSHD --> GUARD
    API --> GRAPH
    MCP --> GUARD
    MCP --> GRAPH
    GRAPH <--> ROUTER <--> LLM(["Groq models"])
    GRAPH <--> RET <--> VEC(["Pinecone, optional"])
    GRAPH --> GROUND
    GRAPH --> GUARD --> LIMITS --> PRIMARY & SBX
    GRAPH <--> APPROVE --> SBX
    LIMITS --> PII --> API
    GRAPH <--> CKPT
    API --> APPDB
    GRAPH --> TRACE
    GRAPH --> WEB(["Web search<br/>SSRF-safe fetch"])
```

| Layer | Path | Responsibility |
|---|---|---|
| Agent | `backend/app/agent` | State, graph, nodes, prompts, model routing, events |
| Database | `backend/app/db` | Engines, introspection, workspaces, snapshots |
| Tools | `backend/app/tools` | SQL guard, execution, charts, schema diff, data generator |
| Retrieval | `backend/app/retrieval` | Indexing, BM25, vector search, value lookup |
| Security | `backend/app/security` | Auth, RBAC, audit, PII, injection scanning, SSRF guard |
| Approvals | `backend/app/workspaces` | Enterprise workspaces, employee agents, passkeys |
| Surfaces | `backend/app/{api,mcp,shell,sshd}` | HTTP API, MCP server, console, SSH server |
| UIs | `frontend/`, `streamlit_ui/` | React app and Studio; Streamlit client |

---

## How the agent works

TextQL is **one checkpointed LangGraph state machine**. The graph decides what happens next, and models are called
at specific points to return structured data that code then checks. One lane, research, is a bounded tool loop where
the model picks its own read-only tools.

### The graph

```mermaid
flowchart TD
    S([START]) --> ingest["ingest<br/>injection scan · clean input<br/>read documents and images"]
    ingest -->|rejected| answer
    ingest --> route["route<br/>rules first, then cheap model"]
    route -->|ambiguous| clarify["clarify ⏸<br/>ask the user"]
    clarify --> route
    route -->|several questions at once| decompose
    decompose -->|independent parts| split["split<br/>run each read"]
    decompose -->|really one| prepare
    split --> answer
    route -->|open-ended · needs the web| research["research<br/>model picks tools"]
    research --> answer
    route -->|data · follow-up · write · shell| prepare["prepare<br/>retrieve · draft · validate · retry"]
    route -->|schema question · smalltalk| reply
    route -->|design advice| advise
    route -->|ready-made reply| answer
    route -->|new project| design["design<br/>draft schema, test in memory"]
    design -->|user says create| create["create_project ⏸"]
    design --> answer
    prepare -->|cheap read| execute
    prepare -->|write or large scan| approval["approval<br/>build the review card"]
    prepare -->|refused or failed| answer
    approval --> confirm["confirm ⏸<br/>human decision"]
    confirm -->|approved| execute["execute<br/>run · mask · chart · snapshot"]
    confirm -->|rejected| answer
    reply --> answer
    advise --> answer
    create --> answer
    execute --> answer["answer<br/>text + sources"]
    answer --> E([END])
```

⏸ marks a LangGraph `interrupt()`. State is saved by `AsyncSqliteSaver`, so a paused run waits for the person and
resumes from the same point.

### One question, end to end

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant A as API
    participant G as Graph
    participant R as Retriever
    participant M as Model
    participant V as Guard
    participant D as Database
    U->>A: "How many orders came through the web channel?"
    A->>G: astream(thread, user, datasource)
    G->>M: route (cheap model, JSON)
    G->>R: rank tables, at most 7
    G->>D: distinct values of low-cardinality columns
    loop up to 3 attempts
        G->>M: draft SQL (strong model)
        G->>V: parse, check tables and columns, inject LIMIT
        G->>G: check string literals exist in the data
    end
    G->>D: EXPLAIN, estimate rows scanned
    G->>D: execute read-only with deadline
    D-->>G: rows
    G->>G: mask PII, pick a chart, cite sources
    G-->>U: SSE: tables, sql, validation, result, chart, answer
```

On the data lane, **the model writes the query, not the answer**. The summary, chart and citations are built by code
from the returned rows.

### Routing: rules before models

`route` tries cheap, predictable checks before spending a model call:

| Order | Signal | Lane |
|:-:|---|---|
| 1 | Input parses as real SQL (not a sentence that starts with "update") | run it through the guard |
| 2 | Request for dummy rows | deterministic data generator |
| 3 | Attached document plus design wording | schema design |
| 4 | Mentions SSH or terminal | terminal |
| 5 | Everything else | intent classifier (confidence below 0.55 asks a question) |

The classifier also flags a message holding several independent questions (each part is drafted, checked and run on
its own, reads only) and questions that need outside facts or several different lookups (research).

Anything that is not real SQL is first scored by Groq's Prompt Guard, and a score of 0.9 or more is refused. It is
a second screen that fails open; the SQL guard is the safety layer.

### Inside `prepare`: the self-correcting loop

1. **Pick tables.** Name and column overlap with the question, then hybrid retrieval score.
2. **Build context.** Documented schema, known column values, glossary terms, similar verified queries, attachment
   text, and your saved instructions and past corrections.
3. **Draft.** The model returns JSON validated by Pydantic, with one repair round if malformed.
4. **Validate.** The AST guard runs. Then `check_literals` rejects filters on values that don't exist,
   such as `status = 'fulfilled'` where the data stores `'D'`.
5. **Retry.** The error goes back to the model. The third attempt switches to the fallback model.
6. **Plan.** Reads estimated to scan more than 400,000 rows pause for approval.

### State, models and events

- **Typed state.** `AgentState` is a `TypedDict` with reducers and holds only JSON-serializable values. Identity,
  token usage and timing live in a separate per-run `RunCtx` that is never checkpointed.
- **Model routing.** Routing uses a small model, drafting and design a large one. Each chain has retries and a
  fallback. A run stops at a 60,000-token budget, and every call records tokens, latency and cost.
- **Streaming.** Progress reaches the UI as typed server-sent events:
  `run_started` `node` `tables` `schema` `sql` `validation` `result` `chart` `shell` `interrupt` `answer` `usage`
  `error` `done`.
- **Learning from feedback.** A thumbs-up stores the question and SQL as a verified example that later drafts retrieve.
  A thumbs-down comment becomes a correction that only your own later drafts see.

---

## Tools

### Used by the live agent

On the data and write lanes these are plain functions the graph nodes call directly. The model does not choose them.

| Capability | What it does |
|---|---|
| `Retriever.search_tables` | BM25 and optional cosine vectors, fused with reciprocal rank fusion |
| `value_hints` / `check_literals` | Ground filters in values that really exist |
| `validate_sql` | Parse, authorize and normalize every statement |
| `explain_sql` | Query plan and scan estimate |
| `run_sql` / `execute_write` | Guarded reads; transactional writes to workspaces |
| `changes_payload` | Turns SQL into a visual schema diff |
| `build_insert` | Faker rows that respect foreign keys, no model involved |
| `make_chart` | Chooses a chart from the result's shape |
| `database_sources` | Cites tables, columns and database location |

### Chosen by the model: research

Open-ended questions and ones needing outside facts run a `create_agent` loop (`agent/research.py`) with at most ten
tool calls inside the run's token budget.

| Tools it can pick | Limits |
|---|---|
| `search_tables` `get_schema` `get_column_values` `lookup_glossary` `find_similar_queries` | your table access only; protected tables are invisible |
| `validate_sql` `explain_sql` `run_sql` `compute` | read-only; personal data masked for non-admins |
| `show_on_schema` | highlights tables on the diagram |
| `web_search` `fetch_page` | pages open only if a search returned them or you typed the address |

It cannot write, run commands or approve anything. Links and images in its answer that point anywhere else are removed,
so a page carrying hidden instructions cannot smuggle data out through a URL.

### Exposed to other AI clients (MCP)

| Tool | Access |
|---|---|
| `list_workspaces` `get_schema` `search_tables` | read |
| `validate_query` `run_query` `explain_plan` `transpile_sql` | read, guarded and audited |
| `ask_textql` | runs the agent; never applies a change |
| `propose_write` `propose_dummy_data` | stores a pending proposal for a human |
| `proposal_status` | read |

Plus a schema resource and three prompt templates. Setup and security details are in [`docs/MCP.md`](docs/MCP.md).

<details>
<summary><b>Built but not yet connected to the graph</b></summary>

<br>

The research agent is not given the `shell`, `preview_schema_change` or `make_chart` tools in
`backend/app/tools/agent_tools.py`. Of the stored memory, only custom instructions and thumbs-down corrections are read;
other preferences are not.

</details>

---

## Safety model

```mermaid
flowchart LR
    IN["SQL from a model,<br/>person or MCP client"] --> A["1 · Parse<br/>sqlglot AST"]
    A --> B["2 · Allow<br/>statement types, functions"]
    B --> C["3 · Authorize<br/>table ACL, protected tables"]
    C --> D["4 · Bound<br/>LIMIT, timeout"]
    D --> E["5 · Enforce<br/>read-only connection<br/>SQLite authorizer"]
    E --> F[(Database)]
```

It **fails closed**: anything that cannot be parsed or understood is refused.

- One statement per read, at most 20 per write, 100 KB maximum.
- Allow-listed functions only. No `ATTACH`, `PRAGMA`, extensions, system tables or cross-database names.
- Read connections open SQLite with `mode=ro` and an authorizer, so the database enforces it too.
- Primary databases are never written.

### Who has to approve what

| Action | Gate |
|---|---|
| Ordinary read | none |
| Read estimated above 400,000 rows | approve in chat |
| Write in your own sandbox | approve the exact SQL; snapshot first |
| Write in an enterprise workspace, from chat | single-use passkey bound to user, session, thread, channel and SQL hash |
| Write or undo in the console, enterprise workspace | the same single-use passkey; workforce also needs `unlock` |
| Write or undo in the console, your own sandbox | type `yes`; snapshot first |
| Create a database from a design | approve |
| Write proposed over MCP | a human with write rights approves within 30 minutes |
| Write to a primary database | refused |

```mermaid
sequenceDiagram
    actor H as Operator
    participant G as Graph
    participant P as Approvals
    participant D as Workspace
    G->>P: issue action (SHA-256 of SQL)
    G-->>H: review card + diagram preview ⏸
    H->>P: request passkey
    P-->>H: one-time key, expires in minutes
    H->>G: approve with key
    G->>P: consume (atomic, once)
    G->>D: re-validate, snapshot, apply
    G->>P: record applied or failed
```

### Around the SQL layer

| Concern | Control |
|---|---|
| Sessions | Argon2 password hashes, JWT cookies, CSRF double-submit |
| Access | `viewer` / `analyst` / `admin` roles and per-user table ACLs |
| Prompt injection | Heuristic scanner; external text fenced as untrusted data |
| SSH | Loopback only, app accounts with terminal rights, lockout after 5 failures, no forwarding, SFTP or exec |
| Sensitive data | PII columns masked for non-admins |
| Accountability | Hash-chained, append-only audit log with a verify endpoint |
| Abuse | Per-user rate limits, body size limits, upload magic-byte checks |
| Browser | Content Security Policy and hardening headers |

---

## Quick start

> **Not open source.** Copying or running this code needs written permission: see [LICENSE](LICENSE).

**Needs:** macOS or Linux, [uv](https://docs.astral.sh/uv/), Node 20.19+.

```bash
git clone https://github.com/avirizzz/TextQL.git && cd TextQL
make setup        # Python 3.12 venv, npm install, backend/.env, seed data
# add GROQ_API_KEY to backend/.env
make dev          # API on :8000, web on :5173
```

The same console is available over SSH with your TextQL account:

```bash
ssh -p 2222 admin@localhost     # then: ssh admin@client-operations
```

Type SQL, `ask <task>`, `snapshot`, `restore <id>` or `help`. Questions the agent asks back are answered at the
`answer>` prompt.

Open <http://localhost:5173> and sign in as `admin`. If `ADMIN_PASSWORD` is empty, a password is generated and printed
once in the backend terminal. Without a Groq key the app runs in manual mode: SQL editor, diagram, terminal and
sandboxes, but no AI answers.

| Setting in `backend/.env` | Purpose |
|---|---|
| `GROQ_API_KEY` | Enables the agent |
| `ADMIN_PASSWORD` | First admin password, 10+ characters |
| `PINECONE_API_KEY` | Optional vector search; lexical search otherwise |
| `SSH_PORT` | SSH console port on 127.0.0.1, `2222` by default; `0` turns it off |
| `MYSQL_URL` | Optional MySQL-backed workspaces; SQLite otherwise |
| `ENTERPRISE_WORKSPACES` | `true` (default): Workforce and Client Operations. `false`: Retail and School primaries |

| Command | Does |
|---|---|
| `make test` | backend tests, frontend build and lint |
| `make evals` / `make evals-offline` | benchmark with or without a model |
| `make dialects-up` | optional Postgres and MySQL containers |

Other surfaces: [Studio](http://localhost:5173/studio.html) · [Streamlit UI](streamlit_ui/README.md) ·
[demo prompts](docs/demo/DEMO_PROMPTS.md)

---

## Evaluation

60 questions against a synthetic retail warehouse (18 tables, 50,000 orders), scored by **result match**, plus table
recall, hallucinated tables and columns, latency, tokens and cost.

| Baseline, `gpt-oss-120b`, 2026-12-14 | |
|---|---|
| Execution accuracy | **41.7%** (easy 77%, medium 50%, hard 29%, ambiguous 0%) |
| Table recall | 90.8% |
| Hallucinated tables / columns | 0.0% / 1.7% |
| Cost per question | ~$0.0006 |

The main failure was coded values such as `'D'` for delivered. Value grounding and the literal check were added
afterwards; the benchmark has not been re-run, so no improvement is claimed. Full report:
[`backend/evals/reports/latest.md`](backend/evals/reports/latest.md).

---

## Limitations

- Single node; the app store is SQLite.
- Queries run on SQLite or MySQL workspaces. Postgres is a translation and test target.
- Split questions answer read-only parts; a change has to be asked for on its own.
- Research can put words from your question or data into a search query sent to DuckDuckGo. Turn it off with
  `WEB_ACCESS_ENABLED=false`.
- The SSH server listens on localhost only.
- Image reading and Prompt Guard rely on Groq preview models.
- HTTP MCP uses bearer tokens; there is no OAuth layer.

## License

Copyright © 2026 Aviral Pratap. All rights reserved. No permission to copy, run, change or sell this code is given
without written approval: see [LICENSE](LICENSE). Components from other projects keep their own licences
([notices](THIRD_PARTY_NOTICES.md)).

<div align="center">
<br>

[Contracts](docs/CONTRACTS.md) · [Capabilities](docs/CAPABILITIES.md) · [Agent design](docs/AGENT_DESIGN.md) · [MCP](docs/MCP.md)

</div>
