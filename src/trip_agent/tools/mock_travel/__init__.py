"""Mock travel providers: a fixed city catalog with synthetic flight, train and hotel prices."""

from trip_agent.tools.mock_travel.catalog import (
    City,
    CityNotCoveredError,
    catalog_lines,
    distance_km,
    load_cities,
    resolve_city,
)
from trip_agent.tools.mock_travel.flights import FlightOption, search_flights
from trip_agent.tools.mock_travel.hotels import HotelOption, search_hotels
from trip_agent.tools.mock_travel.trains import TrainOption, search_trains

__all__ = [
    "City",
    "CityNotCoveredError",
    "FlightOption",
    "HotelOption",
    "TrainOption",
    "catalog_lines",
    "distance_km",
    "load_cities",
    "resolve_city",
    "search_flights",
    "search_hotels",
    "search_trains",
]
