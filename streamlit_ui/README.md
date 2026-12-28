# TextQL Streamlit UI

Standalone Streamlit frontend. It talks to the TextQL backend over HTTP only
(cookie login + CSRF header, SSE for agent runs). It imports nothing from
`backend/` or `frontend/`, so the main app is unaffected.

## Run

```bash
# 1. backend (separate terminal)
cd backend && .venv/bin/uvicorn app.main:app --reload

# 2. this UI
cd streamlit_ui
uv venv --python 3.12 .venv && uv pip install -p .venv -r requirements.txt   # first time
.venv/bin/streamlit run app.py --server.port 8501
```

Open http://localhost:8501 and sign in with your normal TextQL user.
Set `TEXTQL_API_URL` if the backend is not on `http://127.0.0.1:8000`.

## Pages

| Page | Backend endpoints |
|---|---|
| Overview | workspace cards, platform capabilities, MCP status; "Open workspace" |
| Workspace | chat (threads, SSE, approvals, passkey unlock) beside a Schema / SQL / Results workbench |
| Projects | create project workspace, upload/import, snapshots |
| Insights | runs + feedback, metrics, memory, evals, audit, traces |
| MCP | info/config, write proposals, activity, tokens |

## Look
Theme: `.streamlit/config.toml` (palette) + `assets/theme.css` (injected by `lib/ui.py`, local file only).
Matches the main app: black, red `#ef233c`, hard borders, dot grid. Starter prompts: `lib/starters.py`.

## Safety

All guards stay server-side: read-only primary DBs, SELECT-only validation,
per-write human approval, single-use passkeys. This UI only shows the approval
prompts and sends the human's decision.

## Not wired

- Simulated SSH shell (`/ws/terminal` websocket).
- Chat file attachments, thread rename/delete, user preferences page.

Workspace page: left = chat; right = workbench tabs. Schema = interactive ER diagram (React Flow via `streamlit-flow-component`: drag, zoom, minimap, auto-layouts,
click a table to inspect; PK/FK/PII markers, focus + column modes; "Static image" falls back to Graphviz) and table inspector; SQL = validate/plan/run/explain/fix/transpile;
Results = last result from the console or the agent, with chart and CSV.
