"""CLI: run one or all ingest adapters manually.

Run from the repo root (where config.json lives):

    python scripts/ingest.py                        # all sources
    python scripts/ingest.py kulturradet gdp:vinnova
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    from app.config import get_settings  # noqa: E402
    from app.db import init_db  # noqa: E402
    from app.embeddings import get_embedder  # noqa: E402
    from app.ingest import run_all  # noqa: E402
    from ingestion.sources import all_sources  # noqa: E402

    get_settings()  # warm
    embedder = get_embedder()
    init_db(embedder.dim)

    selected = set(sys.argv[1:])
    sources = [s for s in all_sources() if not selected or s.name in selected]
    if not sources:
        print(f"no sources matched {selected}")
        sys.exit(1)
    summary = run_all(sources)
    print("summary:")
    for k, v in summary.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
