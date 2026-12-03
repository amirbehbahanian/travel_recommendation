"""Mock round-trip train prices, only inside a rail region and under a distance cap.

Fare = fixed + per_km * rail_km, where rail_km ~ 1.2x great-circle distance.
Trains get milder seasonality and smaller jumps than flights.
"""

from datetime import date

from pydantic import BaseModel

from trip_agent.tools.mock_travel.catalog import distance_km, resolve_city
from trip_agent.utils.price_dynamics import Dynamics, price_multiplier

TRAIN_DYNAMICS = Dynamics(season_scale=0.5, noise_sigma=0.05, jump_size_range=(0.07, 0.20), holiday_scale=0.5)
RAIL_DETOUR = 1.2
MAX_RAIL_KM = 1200
# rail_region -> (fixed fare, per km, average speed km/h)
RAIL_REGIONS = {
    "europe": (15, 0.12, 160),
    "japan": (15, 0.17, 230),
    "us_northeast": (15, 0.18, 110),
}
CLASS_FACTORS = {"standard": 1.0, "first": 1.6}


class TrainOption(BaseModel):
    origin: str
    destination: str
    travel_class: str
    depart_date: date
    return_date: date
    travelers: int
    hours_each_way: float
    price_per_person_usd: float
    total_usd: float


def search_trains(
    origin: str,
    destination: str,
    depart_date: date,
    return_date: date,
    travelers: int = 1,
) -> list[TrainOption]:
    """Round-trip options, cheapest first. Empty list when no rail link. Raises CityNotCoveredError."""
    o, d = resolve_city(origin), resolve_city(destination)
    if o.id == d.id or o.rail_region is None or o.rail_region != d.rail_region:
        return []
    rail_km = distance_km(o, d) * RAIL_DETOUR
    if rail_km > MAX_RAIL_KM:
        return []
    fixed, per_km, speed = RAIL_REGIONS[o.rail_region]
    base = fixed + per_km * rail_km

    def leg(frm: str, to: str, day: date) -> float:
        key = f"train:{frm}->{to}"
        return base * price_multiplier(key, day, d.peak_month, d.season_amplitude, TRAIN_DYNAMICS)

    round_trip = leg(o.id, d.id, depart_date) + leg(d.id, o.id, return_date)
    options = [
        TrainOption(
            origin=o.id,
            destination=d.id,
            travel_class=cls,
            depart_date=depart_date,
            return_date=return_date,
            travelers=travelers,
            hours_each_way=round(rail_km / speed, 1),
            price_per_person_usd=round(round_trip * factor, 2),
            total_usd=round(round_trip * factor * travelers, 2),
        )
        for cls, factor in CLASS_FACTORS.items()
    ]
    return sorted(options, key=lambda t: t.total_usd)
