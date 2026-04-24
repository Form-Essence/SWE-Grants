# Swedish Grants Search

A self-hostable UI + API that aggregates Swedish grants from multiple sources
and lets you search them with natural language (hybrid keyword + semantic).

No Docker. Just Python, Node, and SQLite.

## Sources (v1)

- **GDP Hub** (`gdphub.se`) — unified open-data standard covering
  **Vinnova**, **Formas**, **Forte**, **Vetenskapsrådet**, and
  **Energimyndigheten**. One API key per agency (free, CC0).
- **Kulturrådet** (Swedish Arts Council) — scraped from
  `kulturradet.se/sok-bidrag/`.
- **Tillväxtverket** (Swedish Agency for Economic and Regional Growth).
- **Almi** — public business financing products.
- **KI A–Ö** — Karolinska Institute's curated A–Ö index of Swedish & Nordic
  research funders (hundreds of foundations).
- **Custom calls** — add project-specific or manually curated opportunities
  through the web UI; they are embedded and fully searchable alongside the rest.

## Architecture

- **Backend**: Python 3.11+ / FastAPI, APScheduler, SQLite with FTS5 and
  [`sqlite-vec`](https://github.com/asg017/sqlite-vec). Everything lives in a
  single `grants.db` file.
- **Search**: hybrid. FTS5 BM25 and vector kNN (cosine) are fused with
  reciprocal-rank fusion (RRF).
- **Embeddings**: local-only via [sentence-transformers](https://www.sbert.net/).
  No API keys; nothing leaves your machine. Default model
  `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (Apache-2.0,
  384-dim, CPU friendly, Swedish + English). Swap by editing `embedder.model` in
  `config.json`. Worth trying:
  - `intfloat/multilingual-e5-small` — stronger, same 384-dim, ~118 MB
  - `intfloat/multilingual-e5-base` — better quality, 768-dim, ~278 MB
  - `KBLab/sentence-bert-swedish-cased` — Swedish-focused, 768-dim
- **Frontend**: React + Vite + Tailwind, dark mode, served as static files by
  the backend in production.
- **Ingestion**: APScheduler cron (default 03:15 UTC daily) runs all adapters.
  Initial ingest fires on first boot when the DB is empty.

## Quick start

Requires **Python 3.11+** and **Node 18+**.

```bash
git clone <this repo> && cd SWE-Grants
cp config.example.json config.json     # edit to add GDP_* keys if you have any (optional)

make install                           # creates backend/.venv, installs deps, builds SPA
make run                               # serves UI + API at http://localhost:8000
```

On first start the backend:

1. Downloads the multilingual MiniLM model (~200 MB, cached in
   `~/.cache/huggingface`).
2. Creates `data/grants.db`.
3. Kicks off an initial ingest across all configured sources in the
   background — watch `/sources` for progress.

### Development mode (hot reload)

Two processes, proxied by Vite:

```bash
make dev                    # backend on :8000, frontend on :5173
```

Or run them separately:

```bash
make dev-backend            # uvicorn --reload on :8000
make dev-frontend           # vite dev server on :5173, proxies /api -> :8000
```

### Manual ingest

```bash
make ingest                                 # all sources
make ingest SOURCES='kulturradet gdp:vinnova ki_foundations'
```

## Running on a personal server (systemd)

After `make install` on the server, register the app as a system service:

```bash
# 1. Generate a unit file with the current paths/user filled in
make systemd-print > /tmp/swe-grants.service

# 2. Review it, then install
sudo mv /tmp/swe-grants.service /etc/systemd/system/swe-grants.service
sudo systemctl daemon-reload
sudo systemctl enable --now swe-grants

# Logs
journalctl -u swe-grants -f
```

The app listens on `:8000` by default. To expose it on the public internet put
it behind nginx — see [`deploy/nginx.conf.example`](deploy/nginx.conf.example).

Useful commands:

```bash
sudo systemctl restart swe-grants        # after pulling updates
sudo systemctl status  swe-grants
make build-frontend && sudo systemctl restart swe-grants   # frontend change
```

## Configuration (`config.json`)

All runtime options live in a single `config.json` at the repo root (copy
`config.example.json` to get started). No environment variables are used.

```json
{
  "db":       { "path": "./data/grants.db" },
  "embedder": { "model": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2" },
  "gdp_keys": { "vinnova": "", "formas": "", "forte": "",
                "vr": "", "energimyndigheten": "" },
  "ingest":   { "cron_hour": 3, "cron_minute": 15, "run_on_startup": true },
  "admin":    { "user": "", "password": "" },
  "server":   { "host": "0.0.0.0", "port": 8000,
                "log_level": "info", "frontend_dist": "./frontend/dist" }
}
```

Notes:

- Relative paths (`db.path`, `server.frontend_dist`) are resolved against the
  folder containing `config.json`.
- `embedder.model` — any Hugging Face id loadable by sentence-transformers
  (dimension must stay consistent for an existing DB; change model only on a
  fresh database or after re-embedding).
- `gdp_keys.*` — per-agency keys from [gdphub.se](https://gdphub.se). Missing
  keys simply mean that agency is skipped during ingest.
- `admin.user` + `admin.password` enable HTTP basic auth on write endpoints
  (`POST/PUT/DELETE /api/custom`, `POST /api/admin/ingest`) when both are set.

The app searches for the config file at `./config.json`, `../config.json`,
then `./backend/config.json`; first hit wins.

## API

| Method & path              | Purpose                                                                 |
|----------------------------|-------------------------------------------------------------------------|
| `POST /api/search`         | Hybrid search. Body: `{ q, sources[], domains[], ..., limit }`          |
| `GET /api/grants/{id}`     | Grant detail                                                            |
| `GET /api/grants/{id}/similar` | Top vector neighbours                                               |
| `GET /api/facets`          | Distinct values for filters + domain/applicant counts                   |
| `GET /api/sources`         | Per-source health + record counts                                       |
| `POST /api/admin/ingest`   | Manually queue an ingest (admin-protected if admin creds set)           |
| `GET/POST/PUT/DELETE /api/custom[/id]` | CRUD for user-curated custom calls                          |
| `GET/POST/DELETE /api/bookmarks[/id]` | Bookmarks                                                    |
| `GET /api/health`          | Health check                                                            |

OpenAPI docs live at `/docs`.

## Platform notes

- **Linux** is the happy path: `sqlite-vec` loads, hybrid search is fully
  enabled.
- **macOS** often ships a `sqlite3` module without `load_extension`. The
  backend depends on **`pysqlite3-binary`** (see [backend/requirements.txt](backend/requirements.txt))
  so `sqlite-vec` can still load. After `make install` or `pip install -r backend/requirements.txt`,
  restart the server. If you still see a warning about `pysqlite3`, the package
  is missing from the venv you are using — run
  `backend/.venv/bin/pip install pysqlite3-binary` and confirm you start the app
  with that same venv’s `uvicorn`/`python`.
- Scrapers target the public HTML of each portal. Layouts change; adapters
  handle failure by logging and marking the source run as errored instead of
  crashing the app.
- The GDP adapter supports the standard `/v1/utlysningar` endpoint. Fields we
  don't explicitly normalize still land in `raw_json` for later use.

## Out of scope (v1)

- LLM chat / RAG answers (the architecture has a hook to add `/api/ask` later).
- EU-level funding (Horizon Europe) — can add as another adapter.
- Application drafting / autofill.
- Multi-user auth.

## License

The data aggregated from the GDP API is CC0. Adapter code is MIT.
