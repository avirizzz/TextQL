# Reuse notes: Dirty_Data_Dancing → AskData

Source: `reference/Dirty_Data_Dancing/` (own repo, single "Initial Commit"). React 18 + TS + Vite client,
Express + sql.js server. No LLM code. All client API calls are hard-coded to `http://localhost:3001`; replace
with a single `API_BASE` from env (`import.meta.env.VITE_API_BASE`).

## Frontend components to port (into `frontend/src/components/`)

| File | Lines | Depends on | Port notes |
|---|---|---|---|
| `client/src/components/Diagram/ERDiagram.tsx` + `.css` | ~1,076 | reactflow, dagre, html-to-image, `useAppStore().schema` | Keep Crow's Foot mode; Chen mode optional. Add props `highlightTables: string[]`, `highlightColumns: Record<string,string[]>`. Schema shape: `{name, columns:[{name,type}], foreignKeys:[{table,from,to}]}`. Remove unused imports (TS6133 at lines 11, 13, 19, 20, 67, 72, 73, 565, 570). |
| `client/src/components/Editor/SqlEditor.tsx` + `.css` | ~212 | @monaco-editor/react, axios, store | Keep Monaco setup + custom theme (`handleEditorWillMount` ~L113) + Ctrl+Enter (~L139). Remove calls to `/api/execute` (L25) and project query history (L70, L92); wire to our `/api/sql/run`, `/api/sql/fix`, `/api/sql/explain`. Fix unused `theme` (L9). README mentions autocomplete, but no completion provider exists in the code; add one from our schema if time allows. |
| `client/src/components/Results/ResultsTable.tsx` + `.css` | ~54 | store | Handles `{columns, values}`; only renders the first result. Add pagination, row count, execution time, multiple results. |
| `client/src/components/Import/ImportModal.tsx` | ~177 | axios, multer endpoint | Optional CSV upload. Server side is re-implemented in Python. Remove unused `fetchSchema` (L19). |
| `client/src/components/Dashboard/Dashboard.tsx` + `.css` | ~383 | many `/api/projects*` endpoints | Optional; only if we add multi-database workspaces. |
| `client/src/store/useAppStore.ts` | ~65 | zustand | Pattern only. Rewrite: chat messages, run status, current SQL, results, schema, highlights. |

Client dependency versions in the old repo: reactflow ^11.10.1, dagre ^0.8.5, html-to-image ^1.11.13,
@monaco-editor/react ^4.6.0, monaco-editor ^0.44.0, zustand ^4.4.7, axios ^1.6.2, lucide-react ^0.294.0.

## Server logic to re-implement in Python (`server/server.ts`)

| Endpoint | Line | What it does | Python equivalent |
|---|---|---|---|
| `GET /api/schema` | ~1028 | `sqlite_master` tables → `PRAGMA table_info` + `PRAGMA foreign_key_list` | `app/db/introspect.py` using SQLAlchemy `inspect()` (works for SQLite and Postgres) |
| `POST /api/explain` | ~1069 | `EXPLAIN QUERY PLAN <sql>` | `app/tools/explain_sql.py`, plus cost heuristics (full scans × table row counts) |
| `POST /api/import` | ~1085 | multer upload → csv-parse → CREATE TABLE + INSERT | Optional `app/api/import.py` with pandas/csv module into a separate writable workspace DB |

## Do not port
- `/api/execute` (~L944): runs arbitrary SQL, no read-only guard, one global in-memory DB.
- Auth (`/api/auth/*`, ~L276–330): plain-text password comparison, mock tokens, no route protection.
- Normalization, Transaction, Relational Algebra, Routine labs; `QueryVisualizer.tsx` (regex simulation, not a real plan).
- Committed build logs (`client/tsc_errors.txt`, `client/eslint_errors.txt`): ~20 TS errors, ~80 lint errors overall.

## Data
- `mega_dataset.sql` (~5 KB): Students, Courses, Instructors, Enrollments, Marks, Course_Instructor. Use for smoke
  tests only. The demo uses the generated sales/ops DB from Phase 1.
