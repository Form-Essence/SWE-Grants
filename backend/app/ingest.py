"""Ingestion runner: pulls all sources, normalizes, embeds, upserts."""
from __future__ import annotations

import logging
import time
from typing import Iterable

from .db import (
    record_run_finish,
    record_run_start,
    upsert_grant,
)
from .embeddings import get_embedder, grant_text

log = logging.getLogger(__name__)


def run_one(source) -> tuple[int, int, int]:
    """Run a single source. Returns (records, inserted, updated)."""
    run_id = record_run_start(source.name)
    inserted = updated = total = 0
    try:
        items = list(source.fetch())
        total = len(items)
        if items:
            embedder = get_embedder()
            texts = [grant_text(g) for g in items]
            vectors = embedder.embed(texts)
        else:
            vectors = []
        for grant, vec in zip(items, vectors):
            ins, upd = upsert_grant(grant, vec)
            inserted += int(ins)
            updated += int(upd)
        record_run_finish(
            run_id, ok=True, records=total, inserted=inserted, updated=updated
        )
        log.info(
            "source %s: %d records (%d new, %d updated)",
            source.name, total, inserted, updated,
        )
        return total, inserted, updated
    except Exception as exc:  # noqa: BLE001 - we want to log and continue
        log.exception("source %s failed", source.name)
        record_run_finish(
            run_id, ok=False, records=total,
            inserted=inserted, updated=updated, error=str(exc),
        )
        return total, inserted, updated


def run_all(sources: Iterable) -> dict:
    started = time.time()
    summary: dict[str, dict] = {}
    for s in sources:
        records, inserted, updated = run_one(s)
        summary[s.name] = {
            "records": records,
            "inserted": inserted,
            "updated": updated,
        }
    summary["_elapsed_sec"] = round(time.time() - started, 2)
    return summary
