"""Base helpers for ingestion sources."""
from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Iterable, Protocol


class Source(Protocol):
    name: str

    def fetch(self) -> Iterable[dict]: ...


def make_id(source: str, source_id: str) -> str:
    return f"{source}:{source_id}"


def content_hash(parts: Iterable[str | None]) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update((p or "").encode("utf-8", errors="ignore"))
        h.update(b"\x1e")
    return h.hexdigest()


def status_from_dates(
    opens_at: datetime | None, deadline: datetime | None
) -> str:
    now = datetime.utcnow()
    if deadline and deadline < now:
        return "closed"
    if opens_at and opens_at > now:
        return "upcoming"
    if deadline or opens_at:
        return "open"
    return "unknown"
