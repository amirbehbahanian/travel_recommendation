"""Mock round-trip flight prices.

One-way base fare = 50 + 0.26 * km^0.8, x1.3 when crossing regions (international
long-haul premium). Each stop makes the fare cheaper and the trip longer.
Seasonality follows the trip's destination for both legs.
"""

from datetime import date

from pydantic import BaseModel

from trip_agent.tools.mock_travel.catalog import City, distance_km, resolve_city
from trip_agent.utils.price_dynamics import Dynamics, price_multiplier

FLIGHT_DYNAMICS = Dynamics()
CRUISE_KMH = 800
SHORT_HAUL_KM = 1000  # below this, only nonstop flights exist
NONSTOP_MAX_KM_UNLESS_HUBS = 2500
# stops -> (fare factor, extra hours per leg)
STOP_RULES = {0: (1.00, 0.0), 1: (0.82, 2.5), 2: (0.70, 5.0)}


class FlightOption(BaseModel):
    origin: str
    destination: str
    stops: int
    depart_date: date
    return_date: date
    travelers: int
    hours_each_way: float
    price_per_person_usd: float
    total_usd: float


def _available_stops(origin: City, dest: City, km: float) -> list[int]:
    if km <= SHORT_HAUL_KM:
        return [0]
    stops = [1]
    if km <= NONSTOP_MAX_KM_UNLESS_HUBS or (origin.hub and dest.hub):
        stops.insert(0, 0)
    if km > 3000:
        stops.append(2)
    return stops


def _one_way_fare(frm: City, to: City, trip_dest: City, d: date, stops: int) -> float:
    km = distance_km(frm, to)
    base = 50 + 0.26 * km**0.8 * (1.3 if frm.region != to.region else 1.0)
    fare_factor, _ = STOP_RULES[stops]
    key = f"flight:{frm.id}->{to.id}:{stops}"
    mult = price_multiplier(key, d, trip_dest.peak_month, trip_dest.season_amplitude, FLIGHT_DYNAMICS)
    return base * fare_factor * mult


def search_flights(
    origin: str,
    destination: str,
    depart_date: date,
    return_date: date,
    travelers: int = 1,
    max_stops: int = 2,
) -> list[FlightOption]:
    """Round-trip economy options, cheapest first. Raises CityNotCoveredError."""
    o, d = resolve_city(origin), resolve_city(destination)
    if o.id == d.id:
        return []
    km = distance_km(o, d)
    options = []
    for stops in _available_stops(o, d, km):
        if stops > max_stops:
            continue
        per_person = _one_way_fare(o, d, d, depart_date, stops) + _one_way_fare(d, o, d, return_date, stops)
        options.append(
            FlightOption(
                origin=o.id,
                destination=d.id,
                stops=stops,
                depart_date=depart_date,
                return_date=return_date,
                travelers=travelers,
                hours_each_way=round(km / CRUISE_KMH + 0.5 + STOP_RULES[stops][1], 1),
                price_per_person_usd=round(per_person, 2),
                total_usd=round(per_person * travelers, 2),
            )
        )
    return sorted(options, key=lambda f: f.total_usd)
