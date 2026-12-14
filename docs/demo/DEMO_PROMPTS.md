# TextQL demo prompts

Everything below is copy-paste ready. Changes never run on their own: chat changes wait for your approval
(Approve card; Client Operations uses a one-time passkey: press **Issue one-time passkey**, paste it, approve),
and terminal changes wait for you to type `yes`. The two security tables (passkeys, approvals) are always refused.

Before you start: run `make dev`, sign in, pick **Client Operations** in the workspace switcher. To record the
behind-the-scenes view, open **http://localhost:5173/studio.html** in a second window (admin only).

---

## 1. Project requirements → new database
Easiest: click **+ New** next to the workspace switcher (top-left TextQL menu), **New workspace** on the
Workspaces page, or **Create a new workspace from your requirements** on the empty chat screen. Give it a name,
describe the project or attach `greenleaf_clinic_requirements.md`, and press **Design it**. Or do it by hand:

1. In chat, attach `docs/demo/greenleaf_clinic_requirements.md` (paperclip) and send:
   `Design a database for the attached requirements.`
   → the diagram shows the proposed tables (Simple view), the chat lists them and the SQL card holds the DDL.
2. Follow-ups (each revises the draft on the diagram):
   - `Why is weight on the pets table instead of on each appointment?`
   - `Also track allergies for each pet.`
   - `How would the loyalty programme fit into this design?`
3. `Create the database` → approve → TextQL builds it with sample rows and switches to it.
4. Work with it:
   - `Show today's appointments per vet`
   - `Which pets are overdue for a vaccination?`
   - `Add a column for preferred contact method to owners` (approve)
   - `Mark invoice 1 as paid` (approve)

No file handy? Paste the requirements as text instead, e.g.
`Design a database for a gym: members, plans, class schedules, trainers, bookings and monthly payments.`

## 2. Client Operations: ask questions (chat)
- `Which clients have open critical incidents right now?`
- `Show work orders that are past due and not complete, with the assigned specialist.`
- `What is the total annual contract value per account tier?`
- `Which invoices are overdue, and for which clients?`
- `Compare average p95 latency per service over the last 30 days.`
- Click the **Incidents** card's *Severity* and *Status* fields on the diagram, then ask:
  `What do these columns mean and how are they used?`
- `How are incidents, work orders and change requests related?`

## 3. Client Operations: change data and structure (chat, needs approval)
- `Assign work order WO-000001 to specialist 3.`
- `Mark incident INC-000001 as resolved now.`
- `Add a new client: code CL-099, name Northwind Freight, industry Logistics, tier standard, status onboarding.`
- `Move change request CHG-000001 to approved.`
- `Add a satisfaction_score column (1-5) to incidents.`
- `Create a table for client contacts: name, email, phone, role, linked to clients.`
- `Add an index to speed up looking up incidents by client and status.`
- `Set every overdue invoice older than 60 days to status overdue.` (multi-row update)
Watch the diagram: the affected table is tagged and the bar says exactly what will change before you approve.

## 4. Client Operations: advice and future plans (nothing changes until you say so)
- `Review this schema. What would you improve?`
- `We plan to start selling a 24/7 premium support add-on to clients. What should change in the database?`
- `How could we speed up the queries that list open incidents per client?`
Then: `Apply the suggested changes` → approve.

## 5. SSH console (Terminal tab)
The terminal is already connected to the active workspace. Try:
```
help
.tables
\d incidents
SELECT incident_code, severity, status FROM incidents WHERE status <> 'resolved' LIMIT 10;
```
Let the agent do the work (it drafts, you type `yes`):
```
ask how many work orders are blocked, grouped by action type
ask assign every queued work order without an owner to specialist 2
ask add a column escalated_at to incidents
ask create a view of overdue invoices with client names
```
Type SQL changes yourself (asks for `yes`):
```
UPDATE work_orders SET status = 'queued' WHERE status = 'blocked' AND id = 1;
snapshot before-cleanup
```
Refused on purpose: `DELETE FROM employee_agent_passkeys;` (security table).

In chat you can also send work to the terminal: `ssh: show the 5 most recent incident updates`.

## 6. Recording the pipeline (Studio)
1. Open http://localhost:5173/studio.html, tick **follow new runs**.
2. Ask any prompt above in the app.
3. Studio picks it up: press **Play** (speed 1× or 2×). Each LangGraph node, LLM call (model, tokens, timing),
   retrieval, SQL-guard check, approval and database step lights up in order. Click any step for details.
