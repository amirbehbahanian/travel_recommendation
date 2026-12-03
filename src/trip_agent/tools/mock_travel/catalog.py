"""The fixed set of cities the mock providers know about."""

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

from trip_agent.utils.geo import haversine_km

CITIES_FILE = Path(__file__).with_name("cities.json")


class City(BaseModel):
    id: str
    name: str
    country: str
    region: str
    airports: list[str]
    lat: float
    lon: float
    hub: bool
    rail_region: str | None
    hotel_base_usd: float  # typical 3-star nightly rate at an average time of year
    peak_month: int
    season_amplitude: float
    tags: list[str]
    aliases: list[str] = []


class CityNotCoveredError(LookupError):
    def __init__(self, query: str):
        super().__init__(f"City not covered: {query!r}")
        self.query = query


@lru_cache
def load_cities() -> dict[str, City]:
    raw = json.loads(CITIES_FILE.read_text(encoding="utf-8"))
    return {c["id"]: City(**c) for c in raw}


def _normalize(text: str) -> str:
    """'Lisbon, Portugal' -> 'lisbon'; 'san_francisco' -> 'san francisco'."""
    return text.split(",")[0].strip().lower().replace("_", " ").replace("-", " ").replace(".", "")


@lru_cache
def _lookup_index() -> dict[str, str]:
    """Maps every accepted spelling (id, name, airport code) to a city id."""
    index: dict[str, str] = {}
    for city in load_cities().values():
        keys = {city.id, city.name, city.name.split(" (")[0], *city.airports, *city.aliases}
        for key in keys:
            index[_normalize(key)] = city.id
    return index


def resolve_city(query: str) -> City:
    """Find a city by id, name or airport code. Raises CityNotCoveredError."""
    city_id = _lookup_index().get(_normalize(query))
    if city_id is None:
        raise CityNotCoveredError(query)
    return load_cities()[city_id]


def distance_km(a: City, b: City) -> float:
    return haversine_km(a.lat, a.lon, b.lat, b.lon)


def catalog_lines(cities: list[City]) -> str:
    """One line per city, for prompts: id | name, country | region | tags."""
    return "\n".join(f"{c.id} | {c.name}, {c.country} | {c.region} | {', '.join(c.tags)}" for c in cities)
