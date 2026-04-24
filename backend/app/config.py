"""JSON-file configuration.

Looked up in this order:
  1. path passed to `load_settings(path)`
  2. ./config.json            (when running from repo root)
  3. ../config.json           (when running from backend/)
  4. ./backend/config.json

A missing config file raises with a pointer to `config.example.json`.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class DBConfig(BaseModel):
    path: str = "./data/grants.db"


class EmbedderConfig(BaseModel):
    model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class GDPKeys(BaseModel):
    vinnova: str = ""
    formas: str = ""
    forte: str = ""
    vr: str = ""
    energimyndigheten: str = ""

    def as_dict(self) -> dict[str, str]:
        return {
            "vinnova": self.vinnova,
            "formas": self.formas,
            "forte": self.forte,
            "vr": self.vr,
            "energimyndigheten": self.energimyndigheten,
        }


class IngestConfig(BaseModel):
    cron_hour: int = 3
    cron_minute: int = 15
    run_on_startup: bool = True


class AdminConfig(BaseModel):
    user: str = ""
    password: str = ""


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "info"
    frontend_dist: str = "./frontend/dist"


class Settings(BaseModel):
    db: DBConfig = Field(default_factory=DBConfig)
    embedder: EmbedderConfig = Field(default_factory=EmbedderConfig)
    gdp_keys: GDPKeys = Field(default_factory=GDPKeys)
    ingest: IngestConfig = Field(default_factory=IngestConfig)
    admin: AdminConfig = Field(default_factory=AdminConfig)
    server: ServerConfig = Field(default_factory=ServerConfig)

    config_path: Optional[Path] = None

    def db_file(self) -> Path:
        raw = Path(self.db.path)
        if not raw.is_absolute() and self.config_path is not None:
            raw = (self.config_path.parent / raw).resolve()
        else:
            raw = raw.expanduser().resolve()
        raw.parent.mkdir(parents=True, exist_ok=True)
        return raw

    def frontend_dist_path(self) -> Path:
        raw = Path(self.server.frontend_dist)
        if not raw.is_absolute() and self.config_path is not None:
            raw = (self.config_path.parent / raw).resolve()
        return raw


# --------------------------------------------------------------------------- #
_SEARCH_PATHS = [
    Path("config.json"),
    Path("../config.json"),
    Path("backend/config.json"),
]


def _find_config() -> Path:
    for p in _SEARCH_PATHS:
        if p.is_file():
            return p.resolve()
    raise FileNotFoundError(
        "config.json not found. Copy config.example.json to config.json at "
        "the repo root and edit it. Searched: "
        + ", ".join(str(p) for p in _SEARCH_PATHS)
    )


def load_settings(path: Optional[Path | str] = None) -> Settings:
    cfg_path = Path(path).resolve() if path else _find_config()
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    s = Settings(**data)
    s.config_path = cfg_path
    return s


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings()
