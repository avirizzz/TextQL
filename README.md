# TextQL

Agentic text-to-SQL platform built with LangChain and LangGraph: ask a question in plain English and get a
validated, read-only SQL query, the results, a chart and an explanation.

The frontend, database components, FastAPI entry point, and browser terminal are built. The remaining routes,
agent supervisor, and evaluation runner are in progress. See [the handoff](docs/HANDOFF.md) for the current status
and [the plan](docs/PLAN.md) for task ownership.

In **Database Workspace**, select a database to see its dialect, access mode, and schema. Search for a table
or a column, then choose **Inspect** for column details, foreign keys, and a row preview. From a table, open
its ER diagram or load a sample `SELECT` into the SQL editor. The workbench keeps a separate draft for each
database while you are signed in, and reopening a conversation selects its original database.
On narrow screens, use the **Chat** and **Workbench** buttons to give each view the full available width.

For local setup, run `make setup` and `make dev`. In the workbench, open **Terminal** to connect to the selected
database. Try `.tables`, `exit`, then `ssh admin@school` (replace `admin` with your username). The terminal is a
simulated database shell, and its direct SQL commands work before the AI agent is attached.
If port 8000 is occupied, run `make dev BACKEND_PORT=8197` to point the app and browser proxy at a free port.

Postgres and MySQL are optional for live dialect tests. With Docker Compose running, use `make dialects-up` and
copy the `POSTGRES_TEST_URL` and `MYSQL_TEST_URL` examples from [docker-compose.yml](docker-compose.yml) into
`backend/.env`. These URLs point to the databases created on your own machine. SQLite and the terminal need neither service.

Set `GROQ_API_KEY` in `backend/.env` for agent calls once the supervisor is integrated. LangSmith tracing also
requires `LANGSMITH_TRACING=true`; `make backend` passes `backend/.env` to Uvicorn so the SDK can read the options.
Check the current code with `ADMIN_PASSWORD= make test` to exercise generated credentials.
