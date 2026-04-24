"""Almi (state-owned business financier) scraper.

Almi offers loans, venture capital and advisory services rather than pure
grants, but for completeness we surface their funding products.
"""
from __future__ import annotations

import logging
from typing import Iterable
from urllib.parse import urljoin

import httpx
from selectolax.parser import HTMLParser

from .base import content_hash, make_id, status_from_dates

log = logging.getLogger(__name__)

LISTING = "https://www.almi.se/lan-finansiering/"
BASE = "https://www.almi.se"


class AlmiSource:
    name = "almi"

    def fetch(self) -> Iterable[dict]:
        out: list[dict] = []
        with httpx.Client(timeout=30.0, follow_redirects=True,
                          headers={"User-Agent": "swe-grants/0.1"}) as client:
            try:
                r = client.get(LISTING)
                if r.status_code != 200:
                    log.warning("almi: listing %s status %s", LISTING, r.status_code)
                    return []
            except httpx.HTTPError as e:
                log.warning("almi: %s", e)
                return []

            tree = HTMLParser(r.text)
            seen: set[str] = set()
            for a in tree.css("main a, article a"):
                href = a.attributes.get("href") or ""
                text = (a.text() or "").strip()
                if not href or not text:
                    continue
                href_l = href.lower()
                if "/lan-finansiering/" not in href_l and "/riskkapital/" not in href_l:
                    continue
                full = urljoin(BASE, href)
                if full.rstrip("/") == LISTING.rstrip("/") or full in seen:
                    continue
                seen.add(full)
                try:
                    d = client.get(full)
                    if d.status_code != 200:
                        continue
                    out.append(self._build_grant(full, text, d.text))
                except httpx.HTTPError:
                    continue
        log.info("almi: built %d products", len(out))
        return out

    @staticmethod
    def _build_grant(url: str, title: str, html: str) -> dict:
        tree = HTMLParser(html)
        h1 = tree.css_first("h1")
        if h1 and h1.text(strip=True):
            title = h1.text(strip=True)
        paragraphs = [p.text(strip=True) for p in tree.css("main p, article p") if p.text(strip=True)]
        summary = paragraphs[0][:600] if paragraphs else ""
        description = "\n".join(paragraphs)[:6000]
        source_id = url.rstrip("/").rsplit("/", 1)[-1]
        grant = {
            "id": make_id("almi", source_id),
            "source": "almi",
            "source_id": source_id,
            "title": title,
            "summary": summary,
            "description": description,
            "agency": "Almi",
            "funder_type": "public",
            "domains": ["business", "loan", "venture-capital"],
            "eligible_applicants": ["company"],
            "currency": "SEK",
            "deadline": None,
            "opens_at": None,
            "url": url,
            "language": "sv",
            "status": status_from_dates(None, None),
            "raw": {},
        }
        grant["content_hash"] = content_hash([title, summary, description, url])
        return grant
