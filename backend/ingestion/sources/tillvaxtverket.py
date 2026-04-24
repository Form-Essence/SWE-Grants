"""Tillväxtverket (Swedish Agency for Economic and Regional Growth) scraper."""
from __future__ import annotations

import logging
from typing import Iterable
from urllib.parse import urljoin

import httpx
from selectolax.parser import HTMLParser

from .base import content_hash, make_id, status_from_dates

log = logging.getLogger(__name__)

LISTINGS = [
    "https://tillvaxtverket.se/tillvaxtverket/sokfinansiering/utlysningar.1139.html",
    "https://tillvaxtverket.se/tillvaxtverket/sokfinansiering/planeradeutlysningar.1954.html",
    "https://tillvaxtverket.se/tillvaxtverket/sokfinansiering.1133.html",
    "https://tillvaxtverket.se/tillvaxtverket/inenglish/financing.4.html",
]
BASE = "https://tillvaxtverket.se"


class TillvaxtverketSource:
    name = "tillvaxtverket"

    def fetch(self) -> Iterable[dict]:
        out: list[dict] = []
        with httpx.Client(timeout=30.0, follow_redirects=True,
                          headers={"User-Agent": "swe-grants/0.1"}) as client:
            seen: set[str] = set()
            for listing in LISTINGS:
                try:
                    resp = client.get(listing)
                    if resp.status_code != 200:
                        continue
                    for href, text in self._extract_program_links(resp.text):
                        full = urljoin(BASE, href)
                        if full in seen:
                            continue
                        seen.add(full)
                        try:
                            d = client.get(full)
                            if d.status_code != 200:
                                continue
                            out.append(self._build_grant(full, text, d.text))
                        except httpx.HTTPError:
                            continue
                except httpx.HTTPError as e:
                    log.warning("tillvaxtverket: %s -> %s", listing, e)
        log.info("tillvaxtverket: built %d grants", len(out))
        return out

    # ------------------------------------------------------------------ #
    @staticmethod
    def _extract_program_links(html: str) -> list[tuple[str, str]]:
        tree = HTMLParser(html)
        out: list[tuple[str, str]] = []
        for a in tree.css("main a, article a"):
            href = a.attributes.get("href") or ""
            text = (a.text() or "").strip()
            if not href or not text or len(text) < 4:
                continue
            if "tillvaxtverket.se" not in href and not href.startswith("/"):
                continue
            href_l = href.lower()
            if any(skip in href_l for skip in (
                "/kontakt", "/om-tillvaxtverket", "/press", "/cookies",
                "/personuppgifter", "/nyheter")):
                continue
            if "sokfinansiering/utlysningar/" not in href_l and "sokfinansiering/planeradeutlysningar/" not in href_l:
                continue
            out.append((href, text))
        return out[:50]

    @staticmethod
    def _build_grant(url: str, title: str, html: str) -> dict:
        tree = HTMLParser(html)
        h1 = tree.css_first("h1")
        if h1 and h1.text(strip=True):
            title = h1.text(strip=True)

        paragraphs = [p.text(strip=True) for p in tree.css("main p, article p") if p.text(strip=True)]
        summary = paragraphs[0][:600] if paragraphs else ""
        description = "\n".join(paragraphs)[:6000]

        source_id = url.rsplit("/", 1)[-1] or url
        grant = {
            "id": make_id("tillvaxtverket", source_id),
            "source": "tillvaxtverket",
            "source_id": source_id,
            "title": title or "(Tillväxtverket grant)",
            "summary": summary,
            "description": description,
            "agency": "Tillväxtverket",
            "funder_type": "public",
            "domains": ["business", "regional-development"],
            "eligible_applicants": ["company", "nonprofit", "municipality"],
            "currency": "SEK",
            "deadline": None,
            "opens_at": None,
            "url": url,
            "language": "sv" if "/inenglish/" not in url else "en",
            "status": status_from_dates(None, None),
            "raw": {},
        }
        grant["content_hash"] = content_hash([title, summary, description, url])
        return grant
