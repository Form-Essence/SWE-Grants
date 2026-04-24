"""Adapter for the GDP (Gemensamma Data-Projektet) APIs.

Standard endpoints (per gdphub.se docs):
  GET /v1/utlysningar      - calls for proposals
  GET /v1/finansierade-aktiviteter - funded activities

Auth: an `Authorization` header carrying the agency-specific API key, issued
through https://gdphub.se .

We only ingest `utlysningar`. The key is supplied via env (one per agency).
If a key is missing we log and skip rather than crash, so a fresh deploy
without keys still boots.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any, Iterable
from urllib.parse import urljoin

import httpx
from dateutil.parser import isoparse
from selectolax.parser import HTMLParser

from app.config import get_settings

from .base import content_hash, make_id, status_from_dates

log = logging.getLogger(__name__)

# Agency display name -> domain hint and inferred funder type.
_AGENCY_DOMAINS = {
    "vinnova": ["innovation", "research", "industry"],
    "formas": ["sustainability", "environment", "research"],
    "forte": ["health", "working-life", "welfare", "research"],
    "vr": ["research", "science"],
    "energimyndigheten": ["energy", "climate", "research"],
}

_WEB_FALLBACKS = {
    "vinnova": {
        "url": "https://www.vinnova.se/sok-finansiering/hitta-finansiering/Search/",
        "kind": "vinnova_json",
    },
    "formas": {
        "url": "https://formas.se/",
        "base": "https://formas.se",
        "include": ("/soka-finansiering/alla-utlysningar/utlysningar/",),
    },
    "forte": {
        "url": "https://forte.se/sok-finansiering/utlysningar",
        "base": "https://forte.se",
        "include": ("/sok-finansiering/utlysningar/",),
    },
    "vr": {
        "url": "https://www.vr.se/",
        "base": "https://www.vr.se",
        "include": ("/aktuellt/generaldirektoren-kommenterar/",),
        "text_contains": ("utlysning", "bidrag"),
    },
    "energimyndigheten": {
        "url": "https://www.energimyndigheten.se/utlysningar/",
        "base": "https://www.energimyndigheten.se",
        "include": ("/utlysningar/",),
        "exclude": ("?",),
    },
}


class GDPSource:
    def __init__(self, agency_key: str, base_url: str, agency_label: str) -> None:
        self.name = f"gdp:{agency_key}"
        self._agency_key = agency_key
        self._base_url = base_url.rstrip("/")
        self._agency_label = agency_label

    def fetch(self) -> Iterable[dict]:
        api_key = get_settings().gdp_keys.as_dict().get(self._agency_key, "")
        if not api_key:
            log.info("%s: no API key set, using public web fallback", self.name)
            return self._fetch_web_fallback()

        headers = {
            "Authorization": api_key,
            "Accept": "application/json",
            "User-Agent": "swe-grants/0.1 (+https://gdphub.se)",
        }

        out: list[dict] = []
        with httpx.Client(timeout=30.0, headers=headers) as client:
            for raw in self._iter_paged(client, "/v1/utlysningar"):
                grant = self._normalize(raw)
                if grant is not None:
                    out.append(grant)
        log.info("%s: fetched %d calls", self.name, len(out))
        if not out:
            out = list(self._fetch_web_fallback())
        return out

    def _fetch_web_fallback(self) -> list[dict]:
        cfg = _WEB_FALLBACKS.get(self._agency_key)
        if cfg is None:
            return []

        headers = {"User-Agent": "swe-grants/0.1", "Accept": "text/html,application/json"}
        try:
            with httpx.Client(timeout=30.0, follow_redirects=True, headers=headers) as client:
                if cfg.get("kind") == "vinnova_json":
                    return self._fetch_vinnova_web(client, cfg["url"])
                resp = client.get(cfg["url"])
                if resp.status_code != 200:
                    log.warning("%s: web fallback %s status %s", self.name, cfg["url"], resp.status_code)
                    return []
                links = self._extract_web_links(resp.text, cfg)
                out = []
                for url, title in links[:60]:
                    try:
                        detail = client.get(url)
                    except httpx.HTTPError:
                        continue
                    html = detail.text if detail.status_code == 200 else ""
                    out.append(self._normalize_web_item(url, title, html))
                log.info("%s: fetched %d calls from web fallback", self.name, len(out))
                return out
        except httpx.HTTPError as exc:
            log.warning("%s: web fallback error %s", self.name, exc)
            return []

    def _fetch_vinnova_web(self, client: httpx.Client, url: str) -> list[dict]:
        resp = client.get(url)
        if resp.status_code != 200:
            log.warning("%s: Vinnova fallback %s status %s", self.name, url, resp.status_code)
            return []
        try:
            data = resp.json()
        except ValueError:
            return []
        out = []
        for item in data.get("FindHitList", []):
            title = item.get("Heading")
            path = item.get("Url")
            if not title or not path:
                continue
            full = urljoin("https://www.vinnova.se", path)
            grant = self._normalize_web_item(full, title, "")
            grant["summary"] = item.get("Teaser") or grant["summary"]
            grant["description"] = grant["summary"]
            grant["content_hash"] = content_hash([grant["title"], grant["summary"], grant["url"]])
            out.append(grant)
        log.info("%s: fetched %d calls from Vinnova web fallback", self.name, len(out))
        return out

    @staticmethod
    def _extract_web_links(html: str, cfg: dict) -> list[tuple[str, str]]:
        tree = HTMLParser(html)
        out: list[tuple[str, str]] = []
        seen: set[str] = set()
        includes = tuple(cfg.get("include") or ())
        excludes = tuple(cfg.get("exclude") or ())
        text_contains = tuple(cfg.get("text_contains") or ())
        base = cfg.get("base") or cfg["url"]
        def add_link(href: str, text: str) -> None:
            href_l = href.lower()
            text_l = text.lower()
            if not href or not text or len(text) < 6:
                return
            if includes and not any(part in href_l for part in includes):
                return
            if excludes and any(part in href_l for part in excludes):
                return
            if text_contains and not any(part in text_l for part in text_contains):
                return
            full = urljoin(base, href).split("#", 1)[0]
            if full in seen or full.rstrip("/") == str(cfg["url"]).rstrip("/"):
                return
            seen.add(full)
            out.append((full, text))

        for a in tree.css("main a, article a, a"):
            href = a.attributes.get("href") or ""
            text = re.sub(r"\s+", " ", (a.text() or "")).strip()
            add_link(href, text)

        for match in re.finditer(r"/(?:[A-Za-z0-9._~%!$&'()*+,;=:@-]+/)*[A-Za-z0-9._~%!$&'()*+,;=:@-]+", html):
            href = match.group(0)
            if includes and not any(part in href.lower() for part in includes):
                continue
            slug = href.rstrip("/").rsplit("/", 1)[-1]
            title = re.sub(r"[-_]+", " ", slug).strip().capitalize()
            add_link(href, title)
        return out

    def _normalize_web_item(self, url: str, title: str, html: str) -> dict:
        summary = ""
        if html:
            tree = HTMLParser(html)
            h1 = tree.css_first("h1")
            if h1 and h1.text(strip=True):
                title = h1.text(strip=True)
            paragraphs = [p.text(strip=True) for p in tree.css("main p, article p, .pagecontent p") if p.text(strip=True)]
            summary = paragraphs[0][:600] if paragraphs else ""
        source_id = url.rstrip("/").rsplit("/", 1)[-1]
        grant = {
            "id": make_id(self.name, source_id),
            "source": self.name,
            "source_id": source_id,
            "title": re.sub(r"\s+", " ", str(title)).strip(),
            "summary": summary,
            "description": summary,
            "agency": self._agency_label,
            "funder_type": "public",
            "domains": list(_AGENCY_DOMAINS.get(self._agency_key, [])),
            "eligible_applicants": ["company", "university", "research-institute", "nonprofit"],
            "min_amount": None,
            "max_amount": None,
            "currency": "SEK",
            "deadline": None,
            "opens_at": None,
            "url": url,
            "language": "sv",
            "status": status_from_dates(None, None),
            "raw": {"fallback": "web"},
        }
        grant["content_hash"] = content_hash([grant["title"], grant["summary"], grant["url"]])
        return grant

    # --------------------------------------------------------------------- #
    def _iter_paged(self, client: httpx.Client, path: str) -> Iterable[dict]:
        limit = 100
        offset = 0
        while True:
            url = f"{self._base_url}{path}"
            try:
                resp = client.get(url, params={"limit": limit, "offset": offset})
            except httpx.HTTPError as exc:
                log.warning("%s: HTTP error %s", self.name, exc)
                return
            if resp.status_code == 404:
                log.warning("%s: %s 404 (endpoint not available?)", self.name, url)
                return
            if resp.status_code >= 400:
                log.warning(
                    "%s: %s -> %s %s",
                    self.name,
                    url,
                    resp.status_code,
                    resp.text[:200],
                )
                return
            try:
                data = resp.json()
            except ValueError:
                log.warning("%s: non-JSON body", self.name)
                return

            items = data if isinstance(data, list) else data.get("data") or data.get("items") or []
            if not items:
                return
            yield from items
            if len(items) < limit:
                return
            offset += limit

    # --------------------------------------------------------------------- #
    @staticmethod
    def _pick(raw: dict, *keys: str) -> Any:
        for k in keys:
            if k in raw and raw[k] not in (None, "", []):
                return raw[k]
        return None

    @staticmethod
    def _to_dt(v: Any) -> datetime | None:
        if not v:
            return None
        if isinstance(v, datetime):
            return v
        try:
            return isoparse(str(v))
        except (ValueError, TypeError):
            return None

    def _normalize(self, raw: dict) -> dict | None:
        source_id = (
            self._pick(raw, "diarienummer", "id", "utlysningId", "callId")
            or raw.get("titel")
        )
        if not source_id:
            return None
        title = self._pick(raw, "titel", "title", "namn") or "(untitled call)"
        summary = self._pick(raw, "beskrivning", "description", "sammanfattning")
        url = self._pick(raw, "url", "lank", "link")
        opens = self._to_dt(self._pick(raw, "oppningsdatum", "opensAt", "startdatum"))
        deadline = self._to_dt(
            self._pick(raw, "sistaAnsokningsdag", "deadline", "slutdatum", "stopdatum")
        )

        grant = {
            "id": make_id(self.name, str(source_id)),
            "source": self.name,
            "source_id": str(source_id),
            "title": str(title).strip(),
            "summary": summary,
            "description": summary,
            "agency": self._agency_label,
            "funder_type": "public",
            "domains": list(_AGENCY_DOMAINS.get(self._agency_key, [])),
            "eligible_applicants": ["company", "university", "research-institute", "nonprofit"],
            "min_amount": None,
            "max_amount": None,
            "currency": "SEK",
            "deadline": deadline,
            "opens_at": opens,
            "url": url,
            "language": "sv",
            "status": status_from_dates(opens, deadline),
            "raw": raw,
        }
        grant["content_hash"] = content_hash(
            [
                grant["title"],
                grant["summary"],
                grant["url"],
                grant["deadline"].isoformat() if grant["deadline"] else None,
                grant["opens_at"].isoformat() if grant["opens_at"] else None,
            ]
        )
        return grant
