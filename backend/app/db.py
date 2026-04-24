"""SQLite connection helpers + DDL bootstrap.

Tries the standard `sqlite3` module first; if it wasn't compiled with
`enable_load_extension` (the default on macOS framework Python), falls back to
`pysqlite3` when available. If both fail, we still operate but without the
vector table - hybrid search degrades to keyword-only.
"""
from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Iterator

from .config import get_settings
from .schema import DDL_STATEMENTS, vec_ddl

log = logging.getLogger(__name__)

_VEC_DIM_KEY = "vec_dim"
_VEC_AVAILABLE = False  # set in _connect()


def _pick_sqlite_module():
    """Return an sqlite3-compatible module that supports extension loading."""
    import sqlite3 as std_sqlite

    def _extensions_supported(mod) -> bool:
        conn = mod.connect(":memory:")
        try:
            conn.enable_load_extension(True)
            return True
        except Exception:  # AttributeError, NotImplementedError, OSError, etc.
            return False
        finally:
            try:
                conn.close()
            except Exception:
                pass

    if _extensions_supported(std_sqlite):
        return std_sqlite

    try:
        import pysqlite3 as alt  # type: ignore
    except ImportError:
        log.warning(
            "SQLite load_extension is unavailable in the stdlib module and "
            "pysqlite3 is not installed; vector search will be disabled. "
            "On platforms that provide it, install with: pip install pysqlite3-binary."
        )
        return std_sqlite

    if _extensions_supported(alt):
        log.info("using pysqlite3 (stdlib sqlite3 could not enable load_extension)")
        return alt

    log.warning(
        "pysqlite3 is installed but load_extension still fails; vector search disabled."
    )
    return std_sqlite


sqlite3 = _pick_sqlite_module()
Row = sqlite3.Row


def _connect(path: Path) -> "sqlite3.Connection":
    global _VEC_AVAILABLE
    conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    try:
        conn.enable_load_extension(True)
        import sqlite_vec

        sqlite_vec.load(conn)
        conn.enable_load_extension(False)
        _VEC_AVAILABLE = True
    except (AttributeError, Exception) as exc:  # noqa: BLE001
        log.warning("sqlite-vec not loaded: %s (keyword-only search)", exc)
        _VEC_AVAILABLE = False
    return conn


def vec_available() -> bool:
    return _VEC_AVAILABLE


_conn: sqlite3.Connection | None = None


def get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = _connect(get_settings().db_file())
    return _conn


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    conn = get_conn()
    conn.execute("BEGIN")
    try:
        yield conn
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


def init_db(vec_dim: int) -> None:
    """Create all base tables + the vec table sized for the active embedder.

    If a vec table already exists with a different dim, drop and recreate it
    (embeddings will be regenerated on the next ingest).
    """
    conn = get_conn()
    for stmt in DDL_STATEMENTS:
        conn.execute(stmt)

    if not vec_available():
        return

    cur = conn.execute("SELECT value FROM meta WHERE key = ?", (_VEC_DIM_KEY,))
    row = cur.fetchone()
    existing_dim = int(row[0]) if row else None
    if existing_dim != vec_dim:
        conn.execute("DROP TABLE IF EXISTS grants_vec;")
        conn.execute(vec_ddl(vec_dim))
        conn.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (_VEC_DIM_KEY, str(vec_dim)),
        )
    else:
        conn.execute(vec_ddl(vec_dim))


def row_to_grant_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["domains"] = json.loads(d.pop("domains_json") or "[]")
    d["eligible_applicants"] = json.loads(d.pop("eligible_applicants_json") or "[]")
    d["raw"] = json.loads(d.pop("raw_json") or "{}")
    return d


def upsert_grant(grant_dict: dict, embedding: list[float] | None) -> tuple[bool, bool]:
    """Insert or update a grant; returns (inserted, updated)."""
    conn = get_conn()
    cur = conn.execute(
        "SELECT content_hash FROM grants WHERE source = ? AND source_id = ?",
        (grant_dict["source"], grant_dict["source_id"]),
    )
    existing = cur.fetchone()
    payload = (
        grant_dict["id"],
        grant_dict["source"],
        grant_dict["source_id"],
        grant_dict["title"],
        grant_dict.get("summary"),
        grant_dict.get("description"),
        grant_dict.get("agency"),
        grant_dict.get("funder_type"),
        json.dumps(grant_dict.get("domains") or []),
        json.dumps(grant_dict.get("eligible_applicants") or []),
        grant_dict.get("min_amount"),
        grant_dict.get("max_amount"),
        grant_dict.get("currency") or "SEK",
        grant_dict["deadline"].isoformat() if grant_dict.get("deadline") else None,
        grant_dict["opens_at"].isoformat() if grant_dict.get("opens_at") else None,
        grant_dict.get("url"),
        grant_dict.get("language"),
        grant_dict.get("status"),
        json.dumps(grant_dict.get("raw") or {}, default=str, ensure_ascii=False),
        grant_dict.get("content_hash"),
    )
    inserted = updated = False
    if existing is None:
        conn.execute(
            """
            INSERT INTO grants (
              id, source, source_id, title, summary, description, agency,
              funder_type, domains_json, eligible_applicants_json,
              min_amount, max_amount, currency, deadline, opens_at, url,
              language, status, raw_json, content_hash
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            payload,
        )
        inserted = True
        _refresh_fts(grant_dict["id"])
        if embedding is not None:
            _store_embedding(grant_dict["id"], embedding)
    elif existing["content_hash"] != grant_dict.get("content_hash"):
        conn.execute(
            """
            UPDATE grants SET
              title=?, summary=?, description=?, agency=?, funder_type=?,
              domains_json=?, eligible_applicants_json=?, min_amount=?, max_amount=?,
              currency=?, deadline=?, opens_at=?, url=?, language=?, status=?,
              raw_json=?, content_hash=?, updated_at=datetime('now')
            WHERE source=? AND source_id=?
            """,
            (
                grant_dict["title"],
                grant_dict.get("summary"),
                grant_dict.get("description"),
                grant_dict.get("agency"),
                grant_dict.get("funder_type"),
                json.dumps(grant_dict.get("domains") or []),
                json.dumps(grant_dict.get("eligible_applicants") or []),
                grant_dict.get("min_amount"),
                grant_dict.get("max_amount"),
                grant_dict.get("currency") or "SEK",
                grant_dict["deadline"].isoformat() if grant_dict.get("deadline") else None,
                grant_dict["opens_at"].isoformat() if grant_dict.get("opens_at") else None,
                grant_dict.get("url"),
                grant_dict.get("language"),
                grant_dict.get("status"),
                json.dumps(grant_dict.get("raw") or {}, default=str, ensure_ascii=False),
                grant_dict.get("content_hash"),
                grant_dict["source"],
                grant_dict["source_id"],
            ),
        )
        updated = True
        _refresh_fts(grant_dict["id"])
        if embedding is not None:
            _store_embedding(grant_dict["id"], embedding)
    return inserted, updated


def _refresh_fts(grant_id: str) -> None:
    conn = get_conn()
    conn.execute("DELETE FROM grants_fts WHERE grant_id = ?", (grant_id,))
    conn.execute(
        """
        INSERT INTO grants_fts(grant_id, title, summary, description, agency)
        SELECT id, title, COALESCE(summary,''), COALESCE(description,''), COALESCE(agency,'')
          FROM grants WHERE id = ?
        """,
        (grant_id,),
    )


def _store_embedding(grant_id: str, vector: list[float]) -> None:
    if not vec_available():
        return
    import struct

    conn = get_conn()
    blob = struct.pack(f"{len(vector)}f", *vector)
    conn.execute("DELETE FROM grants_vec WHERE grant_id = ?", (grant_id,))
    conn.execute(
        "INSERT INTO grants_vec(grant_id, embedding) VALUES (?, ?)",
        (grant_id, blob),
    )


def record_run_start(source: str) -> int:
    cur = get_conn().execute(
        "INSERT INTO source_runs(source, started_at) VALUES (?, datetime('now'))",
        (source,),
    )
    return cur.lastrowid


def record_run_finish(
    run_id: int,
    *,
    ok: bool,
    records: int,
    inserted: int,
    updated: int,
    error: str | None = None,
) -> None:
    get_conn().execute(
        """
        UPDATE source_runs
           SET finished_at = datetime('now'),
               ok = ?, records = ?, inserted = ?, updated = ?, error = ?
         WHERE id = ?
        """,
        (1 if ok else 0, records, inserted, updated, error, run_id),
    )


def all_grant_ids() -> Iterable[str]:
    return [r[0] for r in get_conn().execute("SELECT id FROM grants").fetchall()]
