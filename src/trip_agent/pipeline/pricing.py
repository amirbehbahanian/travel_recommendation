"""Step 4 (code): call the mock travel tools for every shortlisted city.

Every transport option is combined with every hotel option. A city where a tool
returns nothing is dropped, with a caveat that says why.
"""

from dataclasses import dataclass

from trip_agent.pipeline.validate import ResolvedTrip
from trip_agent.schemas.llm_outputs import ShortlistedCity
from trip_agent.schemas.response import TransportChoice
from trip_agent.tools.mock_travel import City, HotelOption, load_cities, search_flights, search_hotels, search_trains

DEFAULT_MAX_STOPS = 2
# Rough food/activities estimate per day, as a share of the city's typical 3-star nightly rate.
DAILY_SPEND_PER_ADULT = 0.5
DAILY_SPEND_PER_CHILD = 0.25


@dataclass
class Candidate:
    city: City
    pick: ShortlistedCity
    transport: TransportChoice
    hotel: HotelOption
    daily_spend_usd: float

    @property
    def total_usd(self) -> float:
        return self.transport.total_usd + self.hotel.total_usd + self.daily_spend_usd


def _transport_options(trip: ResolvedTrip, city: City) -> list[TransportChoice]:
    if not trip.needs_transport:
        return [TransportChoice(mode="none", description="Transport not included", total_usd=0.0)]
    assert trip.origin is not None  # validate() guarantees an origin when transport is needed
    if city.id == trip.origin.id:
        return [TransportChoice(mode="none", description=f"No transport needed: you start in {city.name}", total_usd=0.0)]
    max_stops = trip.request.max_stops if trip.request.max_stops is not None else DEFAULT_MAX_STOPS
    options = [
        TransportChoice(
            mode="flight",
            description=f"Round-trip flight {trip.origin.airports[0]} to {city.airports[0]}, "
            + ("nonstop" if f.stops == 0 else f"{f.stops} stop{'s' if f.stops > 1 else ''}"),
            stops=f.stops,
            hours_each_way=f.hours_each_way,
            total_usd=f.total_usd,
        )
        for f in search_flights(trip.origin.id, city.id, trip.start, trip.end, trip.travelers, max_stops)
    ]
    options += [
        TransportChoice(
            mode="train",
            description=f"Round-trip {t.travel_class} train {trip.origin.name} to {city.name}",
            stops=0,
            hours_each_way=t.hours_each_way,
            total_usd=t.total_usd,
        )
        for t in search_trains(trip.origin.id, city.id, trip.start, trip.end, trip.travelers)
    ]
    return options


def _hotel_options(trip: ResolvedTrip, city: City) -> list[HotelOption]:
    req = trip.request
    max_nightly = None
    if req.budget and req.budget.scope == "hotel_per_night" and req.budget.strictness == "hard":
        max_nightly = req.budget.amount_usd
    return search_hotels(
        city.id,
        trip.start,
        trip.end,
        rooms=trip.rooms,
        min_stars=req.min_hotel_stars or 3,
        required_amenities=list(req.required_amenities),
        max_nightly_usd=max_nightly,
    )


def daily_spend(trip: ResolvedTrip, city: City) -> float:
    per_day = city.hotel_base_usd * (DAILY_SPEND_PER_ADULT * trip.adults + DAILY_SPEND_PER_CHILD * trip.children)
    return round(per_day * trip.nights, 2)


def price_candidates(trip: ResolvedTrip, picks: list[ShortlistedCity]) -> tuple[list[Candidate], list[str]]:
    cities = load_cities()
    candidates: list[Candidate] = []
    caveats: list[str] = []
    for pick in picks:
        city = cities[pick.city_id]
        transports = _transport_options(trip, city)
        if not transports:
            caveats.append(f"No flight or train from {trip.origin.name} to {city.name} matched your limits, so I left it out.")
            continue
        hotels = _hotel_options(trip, city)
        if not hotels:
            wants = ", ".join(trip.request.required_amenities) or "your star level"
            caveats.append(f"No hotel in {city.name} matched {wants}, so I left it out.")
            continue
        spend = daily_spend(trip, city)
        candidates += [Candidate(city, pick, t, h, spend) for t in transports for h in hotels]
    return candidates, caveats
