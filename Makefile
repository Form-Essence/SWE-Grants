SHELL := /bin/bash
.DEFAULT_GOAL := help

VENV       ?= backend/.venv
PY         ?= $(VENV)/bin/python
PIP        ?= $(VENV)/bin/pip
UVICORN    ?= $(VENV)/bin/uvicorn
HOST       ?= 0.0.0.0
PORT       ?= 8000
FRONTEND_DIST ?= $(CURDIR)/frontend/dist

.PHONY: help install install-backend install-frontend build-frontend \
        dev dev-backend dev-frontend run ingest clean clean-data systemd-print

help: ## show available targets
	@awk 'BEGIN{FS=":.*## "} /^[a-zA-Z_-]+:.*## / {printf "  \033[36m%-22s\033[0m %s\n",$$1,$$2}' $(MAKEFILE_LIST) | sort

install: install-backend install-frontend build-frontend ## install everything (backend venv + frontend deps + build SPA)

install-backend: ## create venv and install Python deps
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r backend/requirements.txt

install-frontend: ## install npm packages for the SPA
	cd frontend && npm install

build-frontend: ## build the production SPA into frontend/dist
	cd frontend && npm run build

dev: ## run backend (reload) and frontend (vite) in parallel
	@trap 'kill 0' INT TERM EXIT; \
	$(MAKE) -s dev-backend & \
	$(MAKE) -s dev-frontend & \
	wait

dev-backend: ## run the API with hot reload on :8000 (reads ./config.json)
	$(VENV)/bin/uvicorn --app-dir backend app.main:app --reload --host $(HOST) --port $(PORT)

dev-frontend: ## run the Vite dev server with /api proxy to :8000
	cd frontend && npm run dev

run: build-frontend ## production: build SPA then serve via backend on :PORT
	$(VENV)/bin/uvicorn --app-dir backend app.main:app --host $(HOST) --port $(PORT) --workers 1

ingest: ## run ingestion now (SOURCES='kulturradet gdp:vinnova' for a subset)
	$(VENV)/bin/python scripts/ingest.py $(SOURCES)

clean: ## remove venv and frontend build artefacts
	rm -rf $(VENV) frontend/dist frontend/node_modules

clean-data: ## wipe the SQLite database (keeps schemas)
	rm -f data/grants.db data/grants.db-shm data/grants.db-wal

systemd-print: ## print a ready-to-use systemd unit (paths/user filled in)
	@sed "s|{{PWD}}|$(CURDIR)|g; s|{{USER}}|$$(id -un)|g; s|{{GROUP}}|$$(id -gn)|g" \
	  deploy/swe-grants.service
