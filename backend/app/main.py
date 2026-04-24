"""FastAPI entrypoint: search, custom CRUD, sources health, scheduler."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import get_settings
from .db import get_conn, init_db, row_to_grant_dict, upsert_grant
from .embeddings import get_embedder, grant_text
from .ingest import run_all
from .schema import Grant, GrantCreate, SearchHit, SearchResponse
from .search import Filters, hybrid_search, similar_to

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("swe-grants")

# --------------------------------------------------------------------------- #
app = FastAPI(title="Swedish Grants Search", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_scheduler: BackgroundScheduler | None = None


# --------------------------------------------------------------------------- #
@app.on_event("startup")
def _startup() -> None:
    s = get_settings()
    logging.getLogger().setLevel(s.server.log_level.upper())
    log.info("loaded config from %s", s.config_path)
    embedder = get_embedder()
    log.info("active embedder: %s (dim=%d)", embedder.name, embedder.dim)
    init_db(embedder.dim)

    global _scheduler
    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(
        _ingest_job,
        CronTrigger(hour=s.ingest.cron_hour, minute=s.ingest.cron_minute),
        id="nightly-ingest",
        replace_existing=True,
    )
    _scheduler.start()
    log.info(
        "scheduler started (%02d:%02d UTC)",
        s.ingest.cron_hour, s.ingest.cron_minute,
    )

    if s.ingest.run_on_startup and _grant_count() == 0:
        log.info("DB empty - kicking off initial ingest in background")
        _scheduler.add_job(_ingest_job, id="initial-ingest")


@app.on_event("shutdown")
def _shutdown() -> None:
    if _scheduler:
        _scheduler.shutdown(wait=False)


def _grant_count() -> int:
    return get_conn().execute("SELECT COUNT(*) FROM grants").fetchone()[0]


def _ingest_job() -> None:
    from ingestion.sources import all_sources

    log.info("running scheduled ingest")
    summary = run_all(all_sources())
    log.info("ingest summary: %s", summary)


# --------------------------------------------------------------------------- #
# Auth (optional basic-auth for write endpoints)
# --------------------------------------------------------------------------- #
def require_admin(request: Request) -> None:
    s = get_settings()
    if not s.admin.user or not s.admin.password:
        return  # auth disabled
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("basic "):
        raise HTTPException(status_code=401, detail="auth required",
                            headers={"WWW-Authenticate": "Basic"})
    import base64
    try:
        decoded = base64.b64decode(auth.split(" ", 1)[1]).decode()
        user, _, password = decoded.partition(":")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=401, detail="bad auth header") from e
    if user != s.admin.user or password != s.admin.password:
        raise HTTPException(status_code=403, detail="invalid credentials")


# --------------------------------------------------------------------------- #
# Search
# --------------------------------------------------------------------------- #
class SearchRequest(BaseModel):
    q: str = ""
    sources: Optional[list[str]] = None
    funder_types: Optional[list[str]] = None
    domains: Optional[list[str]] = None
    eligible_applicants: Optional[list[str]] = None
    statuses: Optional[list[str]] = None
    languages: Optional[list[str]] = None
    deadline_before: Optional[datetime] = None
    deadline_after: Optional[datetime] = None
    min_amount: Optional[float] = None
    max_amount: Optional[float] = None
    limit: int = 20


@app.post("/api/search", response_model=SearchResponse)
def api_search(req: SearchRequest) -> SearchResponse:
    f = Filters(
        sources=req.sources,
        funder_types=req.funder_types,
        domains=req.domains,
        eligible_applicants=req.eligible_applicants,
        statuses=req.statuses,
        languages=req.languages,
        deadline_before=req.deadline_before,
        deadline_after=req.deadline_after,
        min_amount=req.min_amount,
        max_amount=req.max_amount,
    )
    raw_hits = hybrid_search(req.q, f, limit=max(1, min(req.limit, 100)))
    hits = [
        SearchHit(
            grant=Grant(**h["grant"]),
            score=h["score"],
            fts_rank=h.get("fts_rank"),
            vec_distance=h.get("vec_distance"),
            snippet=h.get("snippet"),
        )
        for h in raw_hits
    ]
    return SearchResponse(query=req.q, total=len(hits), hits=hits)


# --------------------------------------------------------------------------- #
# Grants CRUD
# --------------------------------------------------------------------------- #
@app.get("/api/grants/{grant_id}", response_model=Grant)
def get_grant(grant_id: str) -> Grant:
    row = get_conn().execute("SELECT * FROM grants WHERE id = ?", (grant_id,)).fetchone()
    if not row:
        raise HTTPException(404, "grant not found")
    return Grant(**row_to_grant_dict(row))


@app.get("/api/grants/{grant_id}/similar")
def grant_similar(grant_id: str, limit: int = 6) -> dict:
    return {"items": similar_to(grant_id, limit=limit)}


@app.post("/api/custom", response_model=Grant, dependencies=[Depends(require_admin)])
def create_custom(payload: GrantCreate) -> Grant:
    source_id = uuid.uuid4().hex[:12]
    embedder = get_embedder()
    grant = {
        "id": f"custom:{source_id}",
        "source": "custom",
        "source_id": source_id,
        "title": payload.title,
        "summary": payload.summary,
        "description": payload.description,
        "agency": payload.agency or "Custom",
        "funder_type": payload.funder_type,
        "domains": payload.domains,
        "eligible_applicants": payload.eligible_applicants,
        "min_amount": payload.min_amount,
        "max_amount": payload.max_amount,
        "currency": payload.currency,
        "deadline": payload.deadline,
        "opens_at": payload.opens_at,
        "url": payload.url,
        "language": payload.language,
        "status": payload.status,
        "raw": {"created_via": "api"},
        "content_hash": uuid.uuid4().hex,
    }
    vec = embedder.embed_one(grant_text(grant))
    upsert_grant(grant, vec)
    return Grant(**grant)


@app.put("/api/custom/{grant_id}", response_model=Grant, dependencies=[Depends(require_admin)])
def update_custom(grant_id: str, payload: GrantCreate) -> Grant:
    row = get_conn().execute("SELECT * FROM grants WHERE id = ?", (grant_id,)).fetchone()
    if not row or row["source"] != "custom":
        raise HTTPException(404, "custom grant not found")
    embedder = get_embedder()
    grant = {
        "id": grant_id,
        "source": "custom",
        "source_id": row["source_id"],
        "title": payload.title,
        "summary": payload.summary,
        "description": payload.description,
        "agency": payload.agency or "Custom",
        "funder_type": payload.funder_type,
        "domains": payload.domains,
        "eligible_applicants": payload.eligible_applicants,
        "min_amount": payload.min_amount,
        "max_amount": payload.max_amount,
        "currency": payload.currency,
        "deadline": payload.deadline,
        "opens_at": payload.opens_at,
        "url": payload.url,
        "language": payload.language,
        "status": payload.status,
        "raw": {"updated_via": "api"},
        "content_hash": uuid.uuid4().hex,
    }
    vec = embedder.embed_one(grant_text(grant))
    upsert_grant(grant, vec)
    return Grant(**grant)


@app.delete("/api/custom/{grant_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_custom(grant_id: str) -> None:
    conn = get_conn()
    row = conn.execute("SELECT source FROM grants WHERE id = ?", (grant_id,)).fetchone()
    if not row or row["source"] != "custom":
        raise HTTPException(404, "custom grant not found")
    conn.execute("DELETE FROM grants_fts WHERE grant_id = ?", (grant_id,))
    from .db import vec_available as _vec
    if _vec():
        conn.execute("DELETE FROM grants_vec WHERE grant_id = ?", (grant_id,))
    conn.execute("DELETE FROM grants WHERE id = ?", (grant_id,))


@app.get("/api/custom")
def list_custom() -> dict:
    rows = get_conn().execute(
        "SELECT * FROM grants WHERE source = 'custom' ORDER BY updated_at DESC"
    ).fetchall()
    return {"items": [row_to_grant_dict(r) for r in rows]}


# --------------------------------------------------------------------------- #
# Bookmarks
# --------------------------------------------------------------------------- #
@app.post("/api/bookmarks/{grant_id}", status_code=201)
def add_bookmark(grant_id: str) -> dict:
    conn = get_conn()
    if not conn.execute("SELECT 1 FROM grants WHERE id = ?", (grant_id,)).fetchone():
        raise HTTPException(404, "grant not found")
    conn.execute(
        "INSERT OR IGNORE INTO bookmarks(grant_id) VALUES (?)", (grant_id,)
    )
    return {"ok": True}


@app.delete("/api/bookmarks/{grant_id}", status_code=204)
def remove_bookmark(grant_id: str) -> None:
    get_conn().execute("DELETE FROM bookmarks WHERE grant_id = ?", (grant_id,))


@app.get("/api/bookmarks")
def list_bookmarks() -> dict:
    rows = get_conn().execute(
        "SELECT g.* FROM bookmarks b JOIN grants g ON g.id = b.grant_id "
        "ORDER BY b.created_at DESC"
    ).fetchall()
    return {"items": [row_to_grant_dict(r) for r in rows]}


# --------------------------------------------------------------------------- #
# Sources health + facets
# --------------------------------------------------------------------------- #
@app.get("/api/sources")
def sources_status() -> dict:
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT source, COUNT(*) AS records
          FROM grants GROUP BY source ORDER BY source
        """
    ).fetchall()
    counts = {r["source"]: r["records"] for r in rows}
    runs = conn.execute(
        """
        SELECT source, MAX(started_at) AS last_run, ok, records, inserted, updated, error
          FROM source_runs GROUP BY source
        """
    ).fetchall()
    last = {
        r["source"]: {
            "last_run": r["last_run"],
            "ok": bool(r["ok"]) if r["ok"] is not None else None,
            "records": r["records"],
            "inserted": r["inserted"],
            "updated": r["updated"],
            "error": r["error"],
        }
        for r in runs
    }
    sources = sorted(set(counts) | set(last))
    return {
        "sources": [
            {"name": s, "records": counts.get(s, 0), **(last.get(s, {}))}
            for s in sources
        ],
        "total_grants": _grant_count(),
        "embedder": get_embedder().name,
    }


@app.get("/api/facets")
def facets() -> dict:
    conn = get_conn()
    sources = [r["source"] for r in conn.execute("SELECT DISTINCT source FROM grants ORDER BY 1")]
    funder_types = [r["funder_type"] for r in conn.execute(
        "SELECT DISTINCT funder_type FROM grants WHERE funder_type IS NOT NULL ORDER BY 1"
    )]
    languages = [r["language"] for r in conn.execute(
        "SELECT DISTINCT language FROM grants WHERE language IS NOT NULL ORDER BY 1"
    )]
    statuses = [r["status"] for r in conn.execute(
        "SELECT DISTINCT status FROM grants WHERE status IS NOT NULL ORDER BY 1"
    )]
    # Aggregate domains and eligibility from JSON columns
    import json as _json
    dom: dict[str, int] = {}
    elig: dict[str, int] = {}
    for r in conn.execute("SELECT domains_json, eligible_applicants_json FROM grants"):
        for d in _json.loads(r["domains_json"] or "[]"):
            dom[d] = dom.get(d, 0) + 1
        for e in _json.loads(r["eligible_applicants_json"] or "[]"):
            elig[e] = elig.get(e, 0) + 1
    return {
        "sources": sources,
        "funder_types": funder_types,
        "languages": languages,
        "statuses": statuses,
        "domains": sorted(dom.items(), key=lambda kv: -kv[1]),
        "eligible_applicants": sorted(elig.items(), key=lambda kv: -kv[1]),
    }


@app.post("/api/admin/ingest", dependencies=[Depends(require_admin)])
def trigger_ingest() -> dict:
    if _scheduler is None:
        raise HTTPException(500, "scheduler not running")
    _scheduler.add_job(_ingest_job, id=f"manual-{uuid.uuid4().hex[:8]}")
    return {"ok": True, "queued": True}


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "grants": _grant_count()}


# --------------------------------------------------------------------------- #
# Static frontend
# --------------------------------------------------------------------------- #
def _maybe_mount_frontend() -> None:
    dist = get_settings().frontend_dist_path()
    if not dist.exists():
        log.info("frontend dist not found at %s; API-only mode", dist)
        return
    assets_dir = dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_catch_all(full_path: str):
        if full_path.startswith("api"):
            raise HTTPException(404)
        target = dist / full_path
        if target.is_file():
            return FileResponse(target)
        return FileResponse(dist / "index.html")


_maybe_mount_frontend()
