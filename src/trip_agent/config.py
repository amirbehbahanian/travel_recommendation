"""Runtime settings, read from environment variables (and a local .env file if present)."""

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    api_key: str | None
    model: str
    effort: str
    search_cache_dir: Path | None
    today: date


def get_settings() -> Settings:
    cache = os.getenv("SEARCH_CACHE_DIR", str(PROJECT_ROOT / ".cache" / "search"))
    today = os.getenv("TRIP_AGENT_TODAY")  # pin "today" for reproducible evals
    return Settings(
        api_key=os.getenv("ANTHROPIC_API_KEY") or None,
        model=os.getenv("CLAUDE_MODEL", "claude-opus-5-5"),
        effort=os.getenv("CLAUDE_EFFORT", "medium"),
        search_cache_dir=Path(cache) if cache.lower() != "off" else None,
        today=date.fromisoformat(today) if today else date.today(),
    )
