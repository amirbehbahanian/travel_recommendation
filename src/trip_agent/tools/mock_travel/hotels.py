"""Mock hotels: 2 generated hotels per star level (3-5) per city, priced per night.

nightly = city_base * star_multiplier * hotel_factor * weekend * dynamics(date)
Hotel attributes (name, amenities, rating) are generated once per hotel from a
seeded RNG, so they are stable across runs.
"""

from datetime import date
from functools import lru_cache

from pydantic import BaseModel

from trip_agent.tools.mock_travel.catalog import City, load_cities, resolve_city
from trip_agent.utils.dates import each_night
from trip_agent.utils.price_dynamics import Dynamics, price_multiplier
from trip_agent.utils.seeded_random import rng_for

HOTEL_DYNAMICS = Dynamics(noise_sigma=0.06, jump_rate_per_day=1 / 45)
STAR_MULTIPLIER = {3: 1.0, 4: 1.7, 5: 3.0}
HOTELS_PER_STAR = 2
WEEKEND_FACTOR = 1.10  # Fri/Sat nights in non-beach cities
RATING_RANGE = {3: (3.6, 4.3), 4: (4.0, 4.6), 5: (4.4, 4.9)}
NAME_WORDS = ["Harbor", "Garden", "Old Town", "Grand", "Riverside", "Plaza", "Palms", "Terrace", "Central", "Royal"]
# The amenity vocabulary is defined once, in trip_agent.schemas.request.Amenity.


class Hotel(BaseModel):
    id: str
    city: str
    name: str
    stars: int
    rating: float
    walkability: int  # 1-10
    amenities: list[str]
    price_factor: float  # fixed per-hotel premium/discount


class HotelOption(BaseModel):
    hotel: Hotel
    check_in: date
    check_out: date
    nights: int
    rooms: int
    avg_nightly_usd: float
    total_usd: float


def _amenity_probabilities(city: City, stars: int) -> dict[str, float]:
    tags = set(city.tags)
    warm = bool(tags & {"beach", "warm"})
    return {
        "pool": 0.85 if warm else 0.25 * (stars - 2),
        "beach_access": 0.65 if "beach" in tags else 0.0,
        "spa": {3: 0.1, 4: 0.4, 5: 0.85}[stars],
        "gym": {3: 0.4, 4: 0.75, 5: 0.95}[stars],
        "family_friendly": 0.8 if "family" in tags else 0.45,
        "adults_only": 0.25 if tags & {"romantic", "relaxing"} else 0.05,
        "boutique": 0.45 if "walkable" in tags else 0.2,
        "breakfast_included": 0.5,
    }


def _generate_hotel(city: City, stars: int, index: int) -> Hotel:
    rng = rng_for("hotel", city.id, stars, index)
    amenities = [a for a, p in _amenity_probabilities(city, stars).items() if rng.random() < p]
    if "adults_only" in amenities and "family_friendly" in amenities:
        amenities.remove("family_friendly")
    word = NAME_WORDS[(rng.randrange(len(NAME_WORDS)) + index) % len(NAME_WORDS)]
    kind = "Resort" if "beach_access" in amenities else ("House" if "boutique" in amenities else "Hotel")
    walk_lo = 7 if "walkable" in city.tags else 3
    return Hotel(
        id=f"{city.id}-{stars}s-{index}",
        city=city.id,
        name=f"{city.name.split(' (')[0]} {word} {kind}",
        stars=stars,
        rating=round(rng.uniform(*RATING_RANGE[stars]), 1),
        walkability=rng.randint(walk_lo, 10),
        amenities=amenities,
        price_factor=round(rng.uniform(0.85, 1.15), 3),
    )


@lru_cache
def hotels_in(city_id: str) -> tuple[Hotel, ...]:
    city = load_cities()[city_id]
    return tuple(_generate_hotel(city, s, i) for s in STAR_MULTIPLIER for i in range(HOTELS_PER_STAR))


def nightly_price(hotel: Hotel, city: City, night: date) -> float:
    base = city.hotel_base_usd * STAR_MULTIPLIER[hotel.stars] * hotel.price_factor
    weekend = WEEKEND_FACTOR if night.weekday() in (4, 5) and "beach" not in city.tags else 1.0
    return base * weekend * price_multiplier(f"hotel:{hotel.id}", night, city.peak_month, city.season_amplitude, HOTEL_DYNAMICS)


def search_hotels(
    city: str,
    check_in: date,
    check_out: date,
    rooms: int = 1,
    min_stars: int = 3,
    max_stars: int = 5,
    required_amenities: list[str] | None = None,
    max_nightly_usd: float | None = None,
) -> list[HotelOption]:
    """Hotels matching the filters, cheapest first. Raises CityNotCoveredError."""
    c = resolve_city(city)
    nights = list(each_night(check_in, check_out))
    if not nights:
        return []
    required = set(required_amenities or [])
    options = []
    for hotel in hotels_in(c.id):
        if not (min_stars <= hotel.stars <= max_stars) or not required <= set(hotel.amenities):
            continue
        per_room = sum(nightly_price(hotel, c, n) for n in nights)
        avg = per_room / len(nights)
        if max_nightly_usd is not None and avg > max_nightly_usd:
            continue
        options.append(
            HotelOption(
                hotel=hotel,
                check_in=check_in,
                check_out=check_out,
                nights=len(nights),
                rooms=rooms,
                avg_nightly_usd=round(avg, 2),
                total_usd=round(per_room * rooms, 2),
            )
        )
    return sorted(options, key=lambda h: h.total_usd)
