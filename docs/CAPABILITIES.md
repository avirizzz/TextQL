# TextQL capability map

Status: ✅ working and tested · ◐ partial (what's missing is stated) · ✗ not built yet. Paths are under `backend/app/`
unless noted. Honest as of the last commit.

## 1. Intelligence & reasoning
| Capability | Status | Where / notes |
|---|---|---|
| Context understanding | ✅ | `agent/nodes/planning.py` (intent routing with conversation history); user can pin tables/columns on the diagram and the question is sent with that context (`frontend/src/stores/workspace.ts`) |
| Reasoning | ✅ | `agent/operation_nodes.py` (plan + SQL draft, structured output) |
| Planning / task decomposition | ✅ | requirements → schema design (`agent/project.py`); multi-part questions are split and each read runs on its own (`agent/multi.py`) |
| Decision-making | ✅ | conditional routing in `agent/operation_graph.py` (answer / clarify / prepare / approval / execute) |
| Self-reflection | ◐ | validation errors fed back into the next SQL attempt; no post-answer reflection step |
| Adaptability | ◐ | retries escalate to a fallback model (`agent/llm.py`); no strategy switching |
| Uncertainty awareness | ✅ | clarifying questions via LangGraph `interrupt` (`planning.clarify`) |

## 2. Memory & knowledge
| Capability | Status | Where / notes |
|---|---|---|
| Short-term memory | ✅ | LangGraph `AsyncSqliteSaver` checkpoints per thread (`bootstrap.open_agent`) |
| Long-term memory | ◐ | `memory/store.py` (prefs, facts, procedures) + API (`api/insights.py`); custom instructions reach the SQL drafter; other preferences and facts are not read |
| Episodic memory | ◐ | feedback records episodes; recall not wired into the graph |
| Semantic memory | ✅ | schema docs, glossary, verified queries in `retrieval/` |
| Procedural memory | ✅ | 👎 comments stored per user and read by that user's SQL drafts (`agent/memory_notes.py`) |
| RAG | ✅ | hybrid BM25 + optional Pinecone vectors (`retrieval/search.py`) feeds table selection |
| Context management | ◐ | only selected tables (≤7) in prompts; no history summarisation |

## 3. Tools & execution
| Capability | Status | Where / notes |
|---|---|---|
| Tool calling / selection | ✅ | research lane picks read-only and web tools (`agent/research.py`); data and write lanes stay a fixed pipeline; live model run not yet verified |
| API integration | ✅ | Groq via `init_chat_model`; optional live Postgres/MySQL (`db/dialects.py`) |
| Database interaction | ✅ | guarded reads, approved sandbox writes (`tools/sql_exec.py`, `api/sql.py`); console over web terminal and real SSH (`shell/`, `sshd/`) |
| Web access | ✅ | research lane: `tools/web.py` + SSRF-safe `security/netguard.py`, search-result or user-typed addresses only; not yet verified against the live web |
| Code execution | ✅ | sandboxed `compute_over_rows` (`tools/compute.py`) |
| Multimodality | ◐ | uploaded documents (pdf/md/txt/sql) are read and images described into the turn (`agent/attachments.py`); images need a Groq vision model, not yet verified live; voice removed by choice |

## 4. Workflow & orchestration
| Capability | Status | Where / notes |
|---|---|---|
| State management | ✅ | `agent/state.py` |
| Conditional routing | ✅ | `agent/operation_graph.py` |
| Parallel execution | ✗ | no `Send` fan-out yet |
| Iterative execution | ✅ | up to 3 generate→validate attempts (`operation_nodes.prepare_operation`) |
| Multi-agent collaboration | ◐ | router / SQL / write / answer specialists inside one graph |
| Checkpointing | ✅ | per-thread checkpoints + time-travel listing (`AgentService.checkpoints`, Trace panel) |

## 5. Reliability & accuracy
| Capability | Status | Where / notes |
|---|---|---|
| Hallucination mitigation / grounding | ◐ | tables/columns checked against the real schema; answer text is not yet fact-checked against rows |
| Output validation | ✅ | deterministic sqlglot guard (`tools/sql_guard.py`), never an LLM |
| Error handling / retries | ✅ | structured-output repair, retry with errors, graceful failure messages |
| Fallback mechanisms | ✅ | fallback model chain (`agent/llm.py`) |
| Structured outputs | ✅ | Pydantic schemas (`agent/schemas.py`) |

## 6. Autonomy & learning
| Capability | Status | Where / notes |
|---|---|---|
| Goal-oriented / proactive | ◐ | agent points at relevant tables on the diagram (`schema` / `tables` events); no proactive suggestions yet |
| Self-correction | ✅ | validation/execution errors loop back (max 3) |
| Feedback integration | ◐ | 👍 becomes a verified example (`add_verified_query`); effect on later answers not yet measured |
| Environmental awareness | ✅ | schema fingerprint re-index (`retrieval`, `api/sql.refresh`) |
| Termination awareness | ✅ | retry cap, recursion limit, per-run token budget (`agent/llm.py`) |

## 7. Security & control
| Capability | Status | Where / notes |
|---|---|---|
| Guardrails | ✅ | read-only engines + SQLite authorizer + AST guard + timeout + row cap (`db/`, `tools/sql_*`) |
| Human-in-the-loop | ✅ | clarify, expensive-query approval, sandbox writes by single-use token (`api/sql.py`) or passkey (managed workspaces) |
| Prompt-injection protection | ✅ | scan + Prompt Guard score + untrusted-content fencing (`security/injection.py`, `agent/llm.py`); SSRF-safe fetch |
| Access control | ✅ | RBAC, per-user table ACL, ownership checks (`security/rbac.py`, `api/*`) |
| Data privacy | ✅ | PII masking in results and samples (`security/pii.py`) |
| Sandboxing | ✅ | isolated SQLite or MySQL sandboxes with snapshots and undo (`db/sandbox.py`, `db/mysql_sandbox.py`) |
| Audit logging | ✅ | hash-chained audit log + verify endpoint (`security/audit.py`) |

## 8. Performance & production readiness
| Capability | Status | Where / notes |
|---|---|---|
| Low latency / token optimisation | ◐ | cheap model for routing, ≤7 tables per prompt; no prompt caching |
| Caching | ◐ | schema + engine caches; no LLM-response cache (deliberately not enabled: prompts contain data) |
| Model routing | ✅ | purpose-based cheap/strong/fallback (`agent/llm.py`) |
| Scalability | ◐ | async API, SQLite app store; single-node design |
| Observability | ✅ | per-run tokens/cost/latency (`api/insights.metrics`); full pipeline recording + replay in the Studio (`agent/trace_recorder.py`, `frontend/src/studio`); LangSmith env wired but untested |
| Evaluation | ✅ | 60-question benchmark (`backend/evals/`), `make evals` |
| Persistence | ✅ | checkpoints, memory, app DB survive restarts (`backend/var/`) |

## 9. User experience
| Capability | Status | Where / notes |
|---|---|---|
| Personalization | ◐ | preferences UI + API; only custom instructions are applied by the agent |
| Streaming | ✅ | SSE node-by-node events to the chat |
| Transparency | ✅ | agent trace, retrieved tables, SQL, validation per attempt, usage footer, schema highlight |
| Interruption support | ✅ | cancel / redirect a running answer |
| Clarification | ✅ | clarify interrupt cards |
