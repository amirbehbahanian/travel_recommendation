"""Step 3 (LLM + web search): pick the N best covered destinations.

Skipped entirely when the user named a destination. The LLM's answer is checked in
code: unknown ids, excluded places and the origin are dropped.
"""

from dataclasses import dataclass

from trip_agent.llm import parse_structured
from trip_agent.pipeline.validate import ResolvedTrip
from trip_agent.prompts import load_prompt
from trip_agent.schemas.llm_outputs import Shortlist, ShortlistedCity
from trip_agent.tools.mock_travel import City, catalog_lines, distance_km, load_cities
from trip_agent.tools.web_search import search_destination_ideas

NEAR_MAX_KM = 1500


@dataclass
class ShortlistResult:
    picks: list[ShortlistedCity]
    sources: list[str]
    searched: bool


def candidate_cities(trip: ResolvedTrip) -> list[City]:
    skip = trip.excluded_ids | ({trip.origin.id} if trip.origin else set())
    cities = [c for c in load_cities().values() if c.id not in skip]
    if trip.near:
        cities = [c for c in cities if c.id != trip.near.id and distance_km(c, trip.near) <= NEAR_MAX_KM]
    return cities


def shortlist(trip: ResolvedTrip, request_text: str, n: int) -> ShortlistResult:
    if trip.destinations:
        picks = [ShortlistedCity(city_id=c.id, vibe_fit=1.0, why="You asked for this destination.", source_urls=[]) for c in trip.destinations]
        return ShortlistResult(picks=picks, sources=[], searched=False)

    candidates = candidate_cities(trip)
    research = search_destination_ideas(request_text, trip.request, candidates)
    hits_text = "\n".join(f"- [{h.query}] {h.title} | {h.url}" for h in research.hits) or "(no search hits)"
    user = (
        f"Trip request: {request_text}\n\n"
        f"Extracted details:\n{trip.request.model_dump_json(exclude={'assumptions'})}\n\n"
        f"Travel dates: {trip.start} to {trip.end}\n\n"
        f"Search summary:\n{research.summary or '(empty)'}\n\nSearch hits:\n{hits_text}"
    )
    result = parse_structured(load_prompt("shortlist", n=n, cities=catalog_lines(candidates)), user, Shortlist)

    allowed = {c.id for c in candidates}
    hit_urls = {h.url for h in research.hits}
    picks: list[ShortlistedCity] = []
    for pick in result.cities:
        if pick.city_id not in allowed or any(p.city_id == pick.city_id for p in picks):
            continue
        pick.vibe_fit = min(1.0, max(0.0, pick.vibe_fit))
        pick.source_urls = [u for u in pick.source_urls if u in hit_urls]
        picks.append(pick)
    sources = list(dict.fromkeys(u for p in picks[:n] for u in p.source_urls))
    return ShortlistResult(picks=picks[:n], sources=sources, searched=True)
