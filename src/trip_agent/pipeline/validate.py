"""Step 2 (code only): decide whether we can plan, must ask, or don't cover the place.

Policy (applied the same way to every request):
- not_covered: any city the user named (origin, destination, "near") is outside the catalog.
- needs_clarification: missing departure city (when transport must be priced), missing
  timing (no month or dates), missing number of travellers, or no idea what kind of trip
  (no destination and no vibe).
- Everything else is inferred, and each inference is listed as an assumption.
"""

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

from trip_agent.schemas.request import TripRequest
from trip_agent.schemas.response import NeedsClarificationResponse, NotCoveredResponse
from trip_agent.tools.mock_travel import City, CityNotCoveredError, load_cities, resolve_city
from trip_agent.utils.dates import first_weekday_on_or_after, next_future_date, next_month_start

DEFAULT_NIGHTS = 5
LONG_WEEKEND_NIGHTS = 3
MAX_NIGHTS = 30
MIN_STARS, MAX_STARS = 3, 5
SATURDAY, FRIDAY = 5, 4

QUESTIONS = {
    "origin": "Where will you be leaving from? A city or airport is fine.",
    "timing": "Roughly when do you want to go? A month is enough.",
    "travelers": "How many people are going? If any are kids, what are their ages?",
    "trip_kind": "What kind of trip are you after: beach, city break, nature, food, something else?",
}


@dataclass
class ResolvedTrip:
    """A request with every field needed for pricing filled in."""

    request: TripRequest
    origin: City | None
    destinations: list[City]
    near: City | None
    excluded_ids: set[str]
    start: date
    end: date
    adults: int
    children: int
    rooms: int
    needs_transport: bool
    assumptions: list[str] = field(default_factory=list)
    caveats: list[str] = field(default_factory=list)

    @property
    def nights(self) -> int:
        return (self.end - self.start).days

    @property
    def travelers(self) -> int:
        return self.adults + self.children


def _resolve_named(names: list[str]) -> tuple[list[City], list[str]]:
    found, missing = [], []
    for name in names:
        try:
            found.append(resolve_city(name))
        except CityNotCoveredError:
            missing.append(name)
    return found, missing


def sanitize(req: TripRequest) -> tuple[TripRequest, list[str]]:
    """Clamp or drop out-of-range values from the LLM so later steps never divide by zero,
    build impossible dates, or filter out every option. Each change is noted."""
    updates: dict = {}
    notes: list[str] = []
    if req.month is not None and not 1 <= req.month <= 12:
        updates["month"] = None
    if req.nights is not None and not 1 <= req.nights <= MAX_NIGHTS:
        updates["nights"] = None
        notes.append(f"Ignored a trip length of {req.nights} nights; trips must be 1-{MAX_NIGHTS} nights.")
    if req.adults is not None and req.adults < 1:
        updates["adults"] = None
    if any(not 0 <= a <= 17 for a in req.child_ages):
        updates["child_ages"] = [a for a in req.child_ages if 0 <= a <= 17]
    if req.min_hotel_stars is not None and not MIN_STARS <= req.min_hotel_stars <= MAX_STARS:
        clamped = min(MAX_STARS, max(MIN_STARS, req.min_hotel_stars))
        updates["min_hotel_stars"] = clamped
        notes.append(f"Hotels here are rated {MIN_STARS}-{MAX_STARS} stars, so I used {clamped} stars as the minimum.")
    if req.max_stops is not None and req.max_stops < 0:
        updates["max_stops"] = None
    if req.budget is not None and req.budget.amount_usd <= 0:
        updates["budget"] = None
        notes.append("Ignored a budget of zero or less.")
    return (req.model_copy(update=updates) if updates else req), notes


def _parse_iso(text: str | None) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def resolve_dates(req: TripRequest, today: date) -> tuple[date, date, list[str]] | None:
    """Concrete (start, end, assumptions), or None when there is no timing information at all."""
    hint = (req.timing_hint or "").lower()
    long_weekend = "long weekend" in hint
    default_nights = LONG_WEEKEND_NIGHTS if long_weekend else DEFAULT_NIGHTS
    nights = req.nights
    notes: list[str] = []
    if nights is None:
        nights = default_nights
        notes.append(f"No trip length given, so I planned {nights} nights.")

    start, end = _parse_iso(req.start_date), _parse_iso(req.end_date)
    if start:
        shifted = next_future_date(start, today)
        if end and end > start:
            return shifted, shifted + (end - start), []
        return shifted, shifted + timedelta(days=nights), notes

    month = req.month or (3 if "spring break" in hint else None)
    if month is None:
        return None
    month_start = next_month_start(month, today)
    if "spring break" in hint:
        start = first_weekday_on_or_after(month_start.replace(day=14), SATURDAY)
    elif long_weekend:
        start = first_weekday_on_or_after(month_start.replace(day=10), FRIDAY)
    else:
        start = first_weekday_on_or_after(month_start.replace(day=10), SATURDAY)
    end = start + timedelta(days=nights)
    notes.append(f"No exact dates given, so I priced {start:%b %d} to {end:%b %d, %Y}.")
    return start, end, notes


def validate(req: TripRequest, today: date) -> ResolvedTrip | NeedsClarificationResponse | NotCoveredResponse:
    req, sanitize_notes = sanitize(req)
    named =[n for n in [req.origin, *req.destinations, req.near] if n]
    found, uncovered = _resolve_named(named)
    if uncovered:
        examples = sorted(c.name for c in load_cities().values())
        return NotCoveredResponse(
            message=f"Sorry, I can't plan trips involving {', '.join(uncovered)} yet. I only have prices for a fixed set of cities.",
            uncovered=uncovered,
            covered_examples=examples,
        )

    origin = resolve_city(req.origin) if req.origin else None
    destinations = [resolve_city(d) for d in req.destinations]
    near = resolve_city(req.near) if req.near else None
    excluded, _ = _resolve_named(req.excluded_places)

    caveats: list[str] = []
    budget_excludes_transport = req.budget is not None and req.budget.scope == "excluding_flights"
    needs_transport = not req.transport_already_booked
    if needs_transport and origin is None and budget_excludes_transport and destinations:
        needs_transport = False
        caveats.append("Flights aren't included: your budget excludes them and no departure city was given.")

    missing = []
    if needs_transport and origin is None:
        missing.append("origin")
    dates = resolve_dates(req, today)
    if dates is None:
        missing.append("timing")
    if req.adults is None:
        missing.append("travelers")
    if not destinations and near is None and not (req.trip_type or req.vibe or req.features):
        missing.append("trip_kind")
    if missing:
        return NeedsClarificationResponse(
            message="Happy to help! I just need a bit more info before I can suggest a trip:",
            questions=[QUESTIONS[m] for m in missing],
            understood=req.model_dump(exclude_defaults=True, exclude={"objectives", "assumptions"}),
        )

    start, end, date_notes = dates
    assumptions = list(req.assumptions) + sanitize_notes + date_notes
    adults = req.adults  # not None here: a missing count is asked about above
    return ResolvedTrip(
        request=req,
        origin=origin,
        destinations=destinations,
        near=near,
        excluded_ids={c.id for c in excluded},
        start=start,
        end=end,
        adults=adults,
        children=len(req.child_ages),
        rooms=max(1, math.ceil(adults / 2)),
        needs_transport=needs_transport,
        assumptions=assumptions,
        caveats=caveats,
    )
