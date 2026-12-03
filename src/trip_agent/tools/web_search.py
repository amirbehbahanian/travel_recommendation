"""Real tool: destination research with Claude's built-in web search.

Claude writes 5 queries from the trip type, vibe and features, runs them, and
summarizes. We keep the top 5 hits per query (25 total) as citable sources.
Results are cached on disk per request text so evals are reproducible and cheap.
"""

from dataclasses import asdict

from trip_agent.config import get_settings
from trip_agent.llm import SearchHit, WebSearchResult, run_web_search
from trip_agent.prompts import load_prompt
from trip_agent.schemas.request import TripRequest
from trip_agent.tools.mock_travel import City
from trip_agent.utils.cache import cache_key, cached_json

QUERIES = 5
HITS_PER_QUERY = 5
CACHE_VERSION = "search-v1"


def search_destination_ideas(request_text: str, req: TripRequest, candidates: list[City]) -> WebSearchResult:
    settings = get_settings()
    system = load_prompt("search", cities=", ".join(c.name for c in candidates))
    user = (
        f"Trip request: {request_text}\n\n"
        f"Trip type: {req.trip_type}\nVibe: {', '.join(req.vibe) or '-'}\nFeatures: {', '.join(req.features) or '-'}\n"
        f"Month: {req.month or req.timing_hint or req.start_date or '-'}\n"
        f"Near: {req.near or '-'}\nAvoid: {', '.join(req.excluded_places) or '-'}"
    )

    def run() -> dict:
        return asdict(run_web_search(system, user, max_uses=QUERIES, hits_per_query=HITS_PER_QUERY))

    key = cache_key(CACHE_VERSION, settings.model, system, user)
    data = cached_json(settings.search_cache_dir, key, run)
    return WebSearchResult(summary=data["summary"], hits=[SearchHit(**h) for h in data["hits"]])
