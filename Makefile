# TextQL dev commands
PY := backend/.venv/bin/python
BACKEND_PORT ?= 8000

.PHONY: setup seed dev backend frontend test lint evals evals-offline dialects-up dialects-down

setup:  ## install backend + frontend deps, build data
	cd backend && uv venv -q --python 3.12 .venv && uv pip install -q --python .venv/bin/python -e ".[dev,dialects]"
	cd frontend && npm install --no-audit --no-fund
	@[ -f backend/.env ] || cp .env.example backend/.env
	$(MAKE) seed

seed:  ## (re)build the read-only datasources
	$(PY) data/seed_retail.py --out data/textql_retail.sqlite --seed 42
	$(PY) data/load_school.py

dev:  ## backend :8000 + frontend :5173
	@trap 'kill 0' INT TERM; $(MAKE) backend & $(MAKE) frontend & wait

backend:
	cd backend && .venv/bin/uvicorn app.main:app --reload --port $(BACKEND_PORT) --ws-max-size 32768 --ws-max-queue 8 $(if $(wildcard backend/.env),--env-file .env)

frontend:
	cd frontend && TEXTQL_BACKEND_PORT=$(BACKEND_PORT) npm run dev

test:
	cd backend && .venv/bin/pytest -q
	cd frontend && npm run build && npm run lint

evals:
	cd backend && .venv/bin/python -m evals.run --limit 60

evals-offline:
	cd backend && .venv/bin/python -m evals.run --offline

dialects-up:  ## optional live Postgres/MySQL for transpile tests
	docker compose up -d

dialects-down:
	docker compose down
