from datetime import date

import pytest

from trip_agent.tools.mock_travel import CityNotCoveredError, resolve_city, search_flights, search_hotels, search_trains

D1, D2 = date(2027, 2, 13), date(2027, 2, 20)


def test_prices_are_reproducible():
    assert search_flights("JFK", "CUN", D1, D2, 2) == search_flights("JFK", "CUN", D1, D2, 2)
    assert search_hotels("cancun", D1, D2) == search_hotels("cancun", D1, D2)


def test_city_lookup_accepts_codes_names_and_aliases():
    assert resolve_city("JFK").id == "new_york"
    assert resolve_city("New York City").id == "new_york"
    assert resolve_city("Lisbon, Portugal").id == "lisbon"
    with pytest.raises(CityNotCoveredError):
        resolve_city("Reykjavik")


def test_short_routes_are_nonstop_only():
    assert [f.stops for f in search_flights("LIS", "OPO", D1, D2)] == [0]


def test_max_stops_filter():
    assert all(f.stops == 0 for f in search_flights("JFK", "LHR", D1, D2, max_stops=0))


def test_trains_only_within_rail_region_and_distance():
    assert search_trains("tokyo", "kyoto", D1, D2)
    assert search_trains("lisbon", "paris", D1, D2) == []  # too far
    assert search_trains("new_york", "miami", D1, D2) == []  # no rail region


def test_hotel_filters():
    for h in search_hotels("cancun", D1, D2, min_stars=4, required_amenities=["pool"]):
        assert h.hotel.stars >= 4 and "pool" in h.hotel.amenities
    assert search_hotels("cancun", D1, D1) == []  # zero nights
