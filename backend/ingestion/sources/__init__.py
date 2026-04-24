"""Ingestion source adapters.

Each adapter implements the `Source` protocol from `base.py`:

    name: str
    def fetch(self) -> Iterable[dict]: ...

`fetch()` returns dicts compatible with `app.schema.Grant` (already
normalized).
"""
from __future__ import annotations

from .almi import AlmiSource
from .base import Source
from .gdp import GDPSource
from .ki_foundations import KIFoundationsSource
from .kulturradet import KulturradetSource
from .tillvaxtverket import TillvaxtverketSource


def all_sources() -> list[Source]:
    return [
        GDPSource("vinnova", "https://api.vinnova.se", "Vinnova"),
        GDPSource("formas", "https://api.formas.se", "Formas"),
        GDPSource("forte", "https://api.forte.se", "Forte"),
        GDPSource("vr", "https://api.vr.se", "Vetenskapsrådet"),
        GDPSource(
            "energimyndigheten",
            "https://api.energimyndigheten.se",
            "Energimyndigheten",
        ),
        KulturradetSource(),
        TillvaxtverketSource(),
        AlmiSource(),
        KIFoundationsSource(),
    ]


__all__ = [
    "Source",
    "GDPSource",
    "KulturradetSource",
    "TillvaxtverketSource",
    "AlmiSource",
    "KIFoundationsSource",
    "all_sources",
]
