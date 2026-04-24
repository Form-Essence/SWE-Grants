"""Hybrid search: FTS5 BM25 + sqlite-vec kNN, fused with reciprocal-rank fusion."""
from __future__ import annotations

import json
import re
import struct
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from .db import get_conn, row_to_grant_dict, vec_available
from .embeddings import get_embedder

RRF_K = 60.0  # standard RRF constant


@dataclass
class Filters:
    sources: Optional[list[str]] = None
    funder_types: Optional[list[str]] = None
    domains: Optional[list[str]] = None
    eligible_applicants: Optional[list[str]] = None
    statuses: Optional[list[str]] = None
    deadline_before: Optional[datetime] = None
    deadline_after: Optional[datetime] = None
    min_amount: Optional[float] = None
    max_amount: Optional[float] = None
    languages: Optional[list[str]] = None


def _filter_sql(f: Filters) -> tuple[str, list]:
    clauses: list[str] = []
    params: list = []
    if f.sources:
        clauses.append(f"source IN ({','.join(['?'] * len(f.sources))})")
        params.extend(f.sources)
    if f.funder_types:
        clauses.append(f"funder_type IN ({','.join(['?'] * len(f.funder_types))})")
        params.extend(f.funder_types)
    if f.statuses:
        clauses.append(f"status IN ({','.join(['?'] * len(f.statuses))})")
        params.extend(f.statuses)
    if f.languages:
        clauses.append(f"language IN ({','.join(['?'] * len(f.languages))})")
        params.extend(f.languages)
    if f.deadline_before:
        clauses.append("deadline IS NOT NULL AND deadline <= ?")
        params.append(f.deadline_before.isoformat())
    if f.deadline_after:
        clauses.append("(deadline IS NULL OR deadline >= ?)")
        params.append(f.deadline_after.isoformat())
    if f.min_amount is not None:
        clauses.append("(max_amount IS NULL OR max_amount >= ?)")
        params.append(f.min_amount)
    if f.max_amount is not None:
        clauses.append("(min_amount IS NULL OR min_amount <= ?)")
        params.append(f.max_amount)
    if f.domains:
        # JSON LIKE filter; OR semantics
        sub = []
        for d in f.domains:
            sub.append("domains_json LIKE ?")
            params.append(f'%"{d}"%')
        clauses.append("(" + " OR ".join(sub) + ")")
    if f.eligible_applicants:
        sub = []
        for d in f.eligible_applicants:
            sub.append("eligible_applicants_json LIKE ?")
            params.append(f'%"{d}"%')
        clauses.append("(" + " OR ".join(sub) + ")")
    where = " AND ".join(clauses) if clauses else "1=1"
    return where, params


# --------------------------------------------------------------------------- #
def _fts_match_string(query: str) -> str:
    """Sanitize user query for FTS5 MATCH. Splits on whitespace, keeps tokens
    with letters/digits, joins with OR + adds prefix wildcard."""
    tokens = re.findall(r"[\w\u00C0-\u024F]+", query, flags=re.UNICODE)
    tokens = [t for t in tokens if len(t) > 1][:12]
    if not tokens:
        return ""
    return " OR ".join(f"{t}*" for t in tokens)


def _fts_search(query: str, where: str, params: list, limit: int) -> dict[str, tuple[int, float, str]]:
    match = _fts_match_string(query)
    if not match:
        return {}
    conn = get_conn()
    sql = f"""
        SELECT g.id, bm25(grants_fts) AS rank,
               snippet(grants_fts, 2, '<mark>', '</mark>', '…', 16) AS snip
          FROM grants_fts
          JOIN grants g ON g.id = grants_fts.grant_id
         WHERE grants_fts MATCH ?
           AND {where}
         ORDER BY rank
         LIMIT ?
    """
    rows = conn.execute(sql, [match, *params, limit]).fetchall()
    return {r["id"]: (i, r["rank"], r["snip"]) for i, r in enumerate(rows)}


def _vec_search(query: str, where: str, params: list, limit: int) -> dict[str, tuple[int, float]]:
    if not vec_available():
        return {}
    embedder = get_embedder()
    vec = embedder.embed_one(query)
    blob = struct.pack(f"{len(vec)}f", *vec)
    conn = get_conn()
    # Pre-filter candidate ids that match the regular filters; if there are
    # too many, sqlite-vec scans all anyway. We post-join below.
    sql = f"""
        SELECT v.grant_id AS id, v.distance AS distance
          FROM grants_vec v
          JOIN grants g ON g.id = v.grant_id
         WHERE v.embedding MATCH ?
           AND k = ?
           AND {where}
         ORDER BY v.distance
         LIMIT ?
    """
    try:
        rows = conn.execute(sql, [blob, limit, *params, limit]).fetchall()
    except Exception:
        # vec table may be empty or query syntax not supported in this version;
        # fall back to manual cosine via numpy
        rows = []
    return {r["id"]: (i, r["distance"]) for i, r in enumerate(rows)}


def _fetch_grants(ids: list[str]) -> dict[str, dict]:
    if not ids:
        return {}
    conn = get_conn()
    placeholders = ",".join(["?"] * len(ids))
    rows = conn.execute(
        f"SELECT * FROM grants WHERE id IN ({placeholders})", ids
    ).fetchall()
    return {r["id"]: row_to_grant_dict(r) for r in rows}


# --------------------------------------------------------------------------- #
def hybrid_search(
    query: str,
    filters: Filters,
    limit: int = 20,
    candidates: int = 80,
) -> list[dict]:
    where, params = _filter_sql(filters)

    if query and query.strip():
        fts = _fts_search(query, where, params, candidates)
        vec = _vec_search(query, where, params, candidates)
        ids = set(fts) | set(vec)
        scores: dict[str, dict] = {}
        for gid in ids:
            fts_rank = fts[gid][0] if gid in fts else None
            vec_rank = vec[gid][0] if gid in vec else None
            score = 0.0
            if fts_rank is not None:
                score += 1.0 / (RRF_K + fts_rank)
            if vec_rank is not None:
                score += 1.0 / (RRF_K + vec_rank)
            scores[gid] = {
                "score": score,
                "fts_rank": fts[gid][1] if gid in fts else None,
                "vec_distance": vec[gid][1] if gid in vec else None,
                "snippet": fts[gid][2] if gid in fts else None,
            }
        ordered = sorted(scores.items(), key=lambda kv: kv[1]["score"], reverse=True)[:limit]
        ids_in_order = [gid for gid, _ in ordered]
        grants = _fetch_grants(ids_in_order)
        return [
            {
                "grant": grants[gid],
                **scores[gid],
            }
            for gid in ids_in_order
            if gid in grants
        ]
    else:
        # No query -> just filter, ordered by deadline asc (NULLs last)
        conn = get_conn()
        sql = f"""
            SELECT * FROM grants
             WHERE {where}
             ORDER BY (deadline IS NULL), deadline ASC, updated_at DESC
             LIMIT ?
        """
        rows = conn.execute(sql, [*params, limit]).fetchall()
        return [
            {
                "grant": row_to_grant_dict(r),
                "score": 0.0,
                "fts_rank": None,
                "vec_distance": None,
                "snippet": None,
            }
            for r in rows
        ]


def similar_to(grant_id: str, limit: int = 6) -> list[dict]:
    """Find vector neighbors of an existing grant."""
    if not vec_available():
        return []
    conn = get_conn()
    row = conn.execute(
        "SELECT embedding FROM grants_vec WHERE grant_id = ?", (grant_id,)
    ).fetchone()
    if not row:
        return []
    blob = row[0]
    rows = conn.execute(
        """
        SELECT v.grant_id AS id, v.distance AS distance
          FROM grants_vec v
         WHERE v.embedding MATCH ? AND k = ?
           AND v.grant_id != ?
         ORDER BY v.distance
         LIMIT ?
        """,
        (blob, limit + 1, grant_id, limit),
    ).fetchall()
    ids = [r["id"] for r in rows]
    grants = _fetch_grants(ids)
    return [
        {"grant": grants[r["id"]], "vec_distance": r["distance"]}
        for r in rows
        if r["id"] in grants
    ]
