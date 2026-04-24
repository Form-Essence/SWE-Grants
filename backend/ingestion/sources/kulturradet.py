"""Kulturrådet (Swedish Arts Council) grants scraper.

Scrapes the public listing at https://www.kulturradet.se/sok-bidrag/. Each
result becomes a `Grant` with funder = "Kulturrådet", domain "arts/culture".

The site is server-rendered HTML; we use selectolax for speed.
"""
from __future__ import annotations

import logging
from typing import Iterable
from urllib.parse import urljoin

import httpx
from selectolax.parser import HTMLParser

from .base import content_hash, make_id, status_from_dates

log = logging.getLogger(__name__)

LISTING_URL = "https://www.kulturradet.se/sok-bidrag/"
BASE = "https://www.kulturradet.se"


class KulturradetSource:
    name = "kulturradet"

    def fetch(self) -> Iterable[dict]:
        try:
            with httpx.Client(timeout=30.0, follow_redirects=True,
                              headers={"User-Agent": "swe-grants/0.1"}) as client:
                resp = client.get(LISTING_URL)
                resp.raise_for_status()
                tree = HTMLParser(resp.text)
                links = self._extract_links(tree)
                log.info("kulturradet: discovered %d grant links", len(links))
                out = []
                for href, title in links:
                    detail_url = urljoin(BASE, href)
                    try:
                        d = client.get(detail_url)
                        if d.status_code != 200:
                            continue
                        out.append(self._build_grant(detail_url, title, d.text))
                    except httpx.HTTPError as e:
                        log.warning("kulturradet: %s -> %s", detail_url, e)
                log.info("kulturradet: built %d grants", len(out))
                return out
        except httpx.HTTPError as exc:
            log.warning("kulturradet: listing fetch failed: %s", exc)
            return []

    # ------------------------------------------------------------------ #
    @staticmethod
    def _extract_links(tree: HTMLParser) -> list[tuple[str, str]]:
        seen: set[str] = set()
        out: list[tuple[str, str]] = []
        for a in tree.css("a"):
            href = a.attributes.get("href") or ""
            text = (a.text() or "").strip()
            if not href or not text:
                continue
            if "/sok-bidrag/" not in href or href.rstrip("/").endswith("/sok-bidrag"):
                continue
            if href in seen:
                continue
            seen.add(href)
            out.append((href, text))
        return out

    # ------------------------------------------------------------------ #
    @staticmethod
    def _build_grant(url: str, title: str, html: str) -> dict:
        tree = HTMLParser(html)
        h1 = tree.css_first("h1")
        if h1 and h1.text(strip=True):
            title = h1.text(strip=True)

        summary = ""
        intro = tree.css_first("article p, main p")
        if intro:
            summary = intro.text(strip=True)[:600]

        body_parts: list[str] = []
        for p in tree.css("article p, main p"):
            t = p.text(strip=True)
            if t:
                body_parts.append(t)
        description = "\n".join(body_parts)[:6000]

        source_id = url.rsplit("/", 1)[-1] or url
        grant = {
            "id": make_id("kulturradet", source_id),
            "source": "kulturradet",
            "source_id": source_id,
            "title": title or "(Kulturrådet grant)",
            "summary": summary,
            "description": description,
            "agency": "Kulturrådet",
            "funder_type": "public",
            "domains": ["arts", "culture"],
            "eligible_applicants": ["individual", "nonprofit", "company"],
            "currency": "SEK",
            "deadline": None,
            "opens_at": None,
            "url": url,
            "language": "sv",
            "status": status_from_dates(None, None),
            "raw": {"html_length": len(html)},
        }
        grant["content_hash"] = content_hash([title, summary, description, url])
        return grant
