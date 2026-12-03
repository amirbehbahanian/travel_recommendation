"""Tiny JSON file cache, used to make web-search results reproducible across eval runs."""

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any


def cache_key(*parts: Any) -> str:
    text = json.dumps(parts, sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:24]


def cached_json(cache_dir: Path | None, key: str, compute: Callable[[], dict]) -> dict:
    """Return the cached dict for `key`, or compute, store and return it. No caching if cache_dir is None."""
    if cache_dir is None:
        return compute()
    path = cache_dir / f"{key}.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass  # unreadable cache entry: recompute and overwrite it
    value = compute()
    cache_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")
    return value
