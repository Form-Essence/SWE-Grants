"""KI A-Ö foundations list - parses Karolinska Institute's curated index of
Swedish & Nordic external research-funding sources to seed a Foundations
catalog. Each entry becomes a `Grant`-shaped record (funder_type=foundation,
status=unknown) so users can search across hundreds of less-discoverable
funders.
"""
from __future__ import annotations

import logging
from typing import Iterable
from urllib.parse import urljoin, urlparse

import httpx
from selectolax.parser import HTMLParser

from .base import content_hash, make_id, status_from_dates

log = logging.getLogger(__name__)

LISTING = (
    "https://staff.ki.se/research-support/research-funding-economy/"
    "step-1-grant-application/swedish-nordic-research-financing/"
    "list-of-swedish-and-nordic-external-funding-sources-a-o"
)


class KIFoundationsSource:
    name = "ki_foundations"

    def fetch(self) -> Iterable[dict]:
        try:
            with httpx.Client(timeout=30.0, follow_redirects=True,
                              headers={"User-Agent": "swe-grants/0.1"}) as client:
                r = client.get(LISTING)
                r.raise_for_status()
        except httpx.HTTPError as e:
            log.warning("ki_foundations: %s", e)
            return []

        tree = HTMLParser(r.text)
        out: list[dict] = []
        seen: set[str] = set()
        for a in tree.css("main a, article a"):
            href = a.attributes.get("href") or ""
            text = (a.text() or "").strip()
            if not href.startswith("http") or not text:
                continue
            host = urlparse(href).netloc.lower()
            if not host or host.endswith("ki.se"):
                continue
            key = host + "|" + text.lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(self._build_grant(text, href, host))

        log.info("ki_foundations: extracted %d external funders", len(out))
        return out

    @staticmethod
    def _build_grant(name: str, url: str, host: str) -> dict:
        source_id = host
        grant = {
            "id": make_id("ki_foundations", source_id),
            "source": "ki_foundations",
            "source_id": source_id,
            "title": name,
            "summary": f"Funding source listed in the Karolinska Institute A-Ö directory of Swedish and Nordic research funders. Visit {host} for current calls.",
            "description": None,
            "agency": name,
            "funder_type": "foundation",
            "domains": ["research", "foundation"],
            "eligible_applicants": ["researcher", "university", "nonprofit"],
            "currency": "SEK",
            "deadline": None,
            "opens_at": None,
            "url": url,
            "language": "en",
            "status": status_from_dates(None, None),
            "raw": {"directory": "KI A-Ö"},
        }
        grant["content_hash"] = content_hash([name, url, host])
        return grant
