"""Pydantic models and SQLite DDL for the Grants store.

Single normalized `grants` table; FTS5 virtual table `grants_fts` for keyword
search; sqlite-vec virtual table `grants_vec` for embeddings.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

FunderType = Literal["public", "private", "foundation", "eu", "regional", "other"]
Status = Literal["open", "upcoming", "closed", "unknown"]
Language = Literal["sv", "en", "other"]


class Grant(BaseModel):
    id: str
    source: str
    source_id: str
    title: str
    summary: Optional[str] = None
    description: Optional[str] = None
    agency: Optional[str] = None
    funder_type: FunderType = "public"
    domains: list[str] = Field(default_factory=list)
    eligible_applicants: list[str] = Field(default_factory=list)
    min_amount: Optional[float] = None
    max_amount: Optional[float] = None
    currency: str = "SEK"
    deadline: Optional[datetime] = None
    opens_at: Optional[datetime] = None
    url: Optional[str] = None
    language: Language = "sv"
    status: Status = "unknown"
    raw: dict[str, Any] = Field(default_factory=dict)
    content_hash: Optional[str] = None


class GrantCreate(BaseModel):
    """Payload for the custom-call CRUD endpoints."""

    title: str
    summary: Optional[str] = None
    description: Optional[str] = None
    agency: Optional[str] = None
    funder_type: FunderType = "other"
    domains: list[str] = Field(default_factory=list)
    eligible_applicants: list[str] = Field(default_factory=list)
    min_amount: Optional[float] = None
    max_amount: Optional[float] = None
    currency: str = "SEK"
    deadline: Optional[datetime] = None
    opens_at: Optional[datetime] = None
    url: Optional[str] = None
    language: Language = "en"
    status: Status = "open"


class SearchHit(BaseModel):
    grant: Grant
    score: float
    fts_rank: Optional[float] = None
    vec_distance: Optional[float] = None
    snippet: Optional[str] = None


class SearchResponse(BaseModel):
    query: str
    total: int
    hits: list[SearchHit]


# --------------------------------------------------------------------------- #
# DDL
# --------------------------------------------------------------------------- #

DDL_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS grants (
        id TEXT PRIMARY KEY,
        source TEXT NOT NULL,
        source_id TEXT NOT NULL,
        title TEXT NOT NULL,
        summary TEXT,
        description TEXT,
        agency TEXT,
        funder_type TEXT,
        domains_json TEXT,
        eligible_applicants_json TEXT,
        min_amount REAL,
        max_amount REAL,
        currency TEXT DEFAULT 'SEK',
        deadline TEXT,
        opens_at TEXT,
        url TEXT,
        language TEXT,
        status TEXT,
        raw_json TEXT,
        content_hash TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(source, source_id)
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_grants_status ON grants(status);",
    "CREATE INDEX IF NOT EXISTS idx_grants_deadline ON grants(deadline);",
    "CREATE INDEX IF NOT EXISTS idx_grants_agency ON grants(agency);",
    "CREATE INDEX IF NOT EXISTS idx_grants_source ON grants(source);",
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS grants_fts USING fts5(
        grant_id UNINDEXED,
        title, summary, description, agency,
        tokenize='unicode61 remove_diacritics 2'
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS bookmarks (
        grant_id TEXT PRIMARY KEY REFERENCES grants(id) ON DELETE CASCADE,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS source_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL,
        started_at TEXT NOT NULL,
        finished_at TEXT,
        ok INTEGER,
        records INTEGER DEFAULT 0,
        inserted INTEGER DEFAULT 0,
        updated INTEGER DEFAULT 0,
        error TEXT
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_source_runs_source ON source_runs(source, started_at DESC);",
    """
    CREATE TABLE IF NOT EXISTS meta (
        key TEXT PRIMARY KEY,
        value TEXT
    );
    """,
]


def vec_ddl(dim: int) -> str:
    """Return DDL for the sqlite-vec table sized for the active embedder."""
    return f"""
    CREATE VIRTUAL TABLE IF NOT EXISTS grants_vec USING vec0(
        grant_id TEXT PRIMARY KEY,
        embedding FLOAT[{dim}]
    );
    """
