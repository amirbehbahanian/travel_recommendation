"""Entry point: plan_trip(text) -> TripIdeaResponse.

A fixed workflow, not a free-form agent loop:
  extract (LLM) -> validate (code) -> shortlist (LLM + web search) -> price (code, mock tools)
  -> rank (code, brute force) -> compose (LLM, text only)
"""

import sys
import traceback
from dataclasses import dataclass, field
from datetime import date

from trip_agent.config import get_settings
from trip_agent.llm import LLMError
from trip_agent.pipeline.compose import compose_text
from trip_agent.pipeline.extract import extract_request
from trip_agent.pipeline.pricing import Candidate, price_candidates
from trip_agent.pipeline.ranking import RankingResult, ScoredCandidate, Strategy, score_candidates, select
from trip_agent.pipeline.shortlist import ShortlistResult, shortlist
from trip_agent.pipeline.validate import ResolvedTrip, validate
from trip_agent.schemas.request import TripRequest
from trip_agent.schemas.response import (
    BudgetCheck,
    CostBreakdown,
    Destination,
    ErrorResponse,
    HotelChoice,
    NotCoveredResponse,
    OkResponse,
    Party,
    TravelDates,
    TripIdeaResponse,
    TripOption,
)
from trip_agent.tools.mock_travel import load_cities

DEFAULT_SHORTLIST_SIZE = 5  # candidates priced; 3 are returned. Chosen from the eval's strategy experiment.
COMPARED_LABEL = {
    "all_in": "total",
"excluding_flights": "total_excluding_transport",
    "hotel_per_night": "hotel_avg_nightly",
}


@dataclass
class PipelineTrace:
    """Every intermediate result, so evals can inspect or re-rank without new LLM calls."""

    response: TripIdeaResponse | None = None
    request: TripRequest | None = None
    trip: ResolvedTrip | None = None
    shortlist: ShortlistResult | None = None
    candidates: list[Candidate] = field(default_factory=list)
    ranking: RankingResult | None = None


def _no_options(message: str, caveats: list[str]) -> NotCoveredResponse:
    detail = " ".join(caveats)
    return NotCoveredResponse(
        message=f"{message} {detail}".strip(),
        uncovered=[],
        covered_examples=sorted(c.name for c in load_cities().values()),
    )


def party_summary(adults: int, child_ages: list[int]) -> str:
    """'Planned for 2 adults and 2 children (ages 6, 9).'"""
    text = f"{adults} adult{'s' if adults != 1 else ''}"
    if child_ages:
        n = len(child_ages)
        text += f" and {n} child{'ren' if n != 1 else ''} (age{'s' if n != 1 else ''} {', '.join(map(str, child_ages))})"
    return f"Planned for {text}."


def _to_option(s: ScoredCandidate, why: str) -> TripOption:
    c = s.candidate
    h = c.hotel
    return TripOption(
        destination=Destination(id=c.city.id, name=c.city.name, country=c.city.country),
        why=why,
        vibe_fit=c.pick.vibe_fit,
        transport=c.transport,
        hotel=HotelChoice(
            name=h.hotel.name,
            stars=h.hotel.stars,
            rating=h.hotel.rating,
            amenities=h.hotel.amenities,
            avg_nightly_usd=h.avg_nightly_usd,
            nights=h.nights,
            rooms=h.rooms,
            total_usd=h.total_usd,
        ),
        cost=CostBreakdown(
            transport_usd=c.transport.total_usd,
            hotel_usd=h.total_usd,
            transport_plus_hotel_usd=round(c.transport.total_usd + h.total_usd, 2),
            est_daily_spend_usd=c.daily_spend_usd,
            total_usd=round(c.total_usd, 2),
        ),
        budget_status=s.budget_status,
        score=s.score,
        score_breakdown=s.breakdown,
    )


def run_pipeline(
    text: str,
    *,
    strategy: Strategy = "best_per_destination",
    shortlist_size: int = DEFAULT_SHORTLIST_SIZE,
    today: date | None = None,
) -> PipelineTrace:
    trace = PipelineTrace()
    today = today or get_settings().today
    try:
        trace.request = extract_request(text, today)
        checked = validate(trace.request, today)
        if not isinstance(checked, ResolvedTrip):
            trace.response = checked
            return trace
        trip = trace.trip = checked

        trace.shortlist = shortlist(trip, text, shortlist_size)
        if not trace.shortlist.picks:
            trace.response = _no_options("I couldn't find a destination I can price that fits this request.", trip.caveats)
            return trace

        trace.candidates, price_caveats = price_candidates(trip, trace.shortlist.picks)
        trace.ranking = score_candidates(trace.candidates, trip)
        chosen = select(trace.ranking.ranked, strategy)
        caveats = trip.caveats + price_caveats + trace.ranking.caveats
        if not chosen:
            trace.response = _no_options("None of the places I shortlisted had transport and hotels matching your limits.", caveats)
            return trace

        text_parts = compose_text(text, trip, chosen, caveats)
        why_by_number = {o.option_number: o.why for o in text_parts.options}
        budget = trip.request.budget
        trace.response = OkResponse(
            request_summary=text_parts.request_summary,
            dates=TravelDates(start=trip.start, end=trip.end, nights=trip.nights),
            travelers=trip.travelers,
            party=Party(
                adults=trip.adults,
                child_ages=trip.request.child_ages,
                summary=party_summary(trip.adults, trip.request.child_ages),
            ),
            options=[_to_option(s, why_by_number.get(i, s.candidate.pick.why)) for i, s in enumerate(chosen, 1)],
            budget_check=BudgetCheck(
                limit_usd=budget.amount_usd,
                scope=budget.scope,
                strictness=budget.strictness,
                compared_amount=COMPARED_LABEL[budget.scope],
                all_options_within=all(s.budget_status == "within" for s in chosen),
            )
            if budget
            else None,
            assumptions=trip.assumptions,
            caveats=list(dict.fromkeys(caveats + text_parts.caveats)),
            sources=trace.shortlist.sources,
        )
    except LLMError as e:
        trace.response = ErrorResponse(kind=e.kind, message=e.message)
    except Exception as e:  # a bug must still produce a typed response, not a traceback
        traceback.print_exc(file=sys.stderr)
        trace.response = ErrorResponse(kind="internal", message=f"Unexpected error: {type(e).__name__}: {e}")
    return trace


def plan_trip(text: str, **kwargs) -> TripIdeaResponse:
    return run_pipeline(text, **kwargs).response
