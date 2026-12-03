from datetime import date

import pytest

from trip_agent.schemas.request import Objectives, TripRequest

TODAY = date(2026, 12, 2)


def make_request(**overrides) -> TripRequest:
    fields = dict(
        origin="JFK",
        start_date=None,
        end_date=None,
        month=2,
        timing_hint=None,
        nights=7,
        adults=2,
        child_ages=[],
        budget=None,
        min_hotel_stars=None,
        required_amenities=[],
        preferred_amenities=[],
        max_stops=None,
        transport_already_booked=False,
        destinations=[],
        near=None,
        excluded_places=[],
        trip_type="beach",
        vibe=["relaxing"],
        features=[],
        objectives=Objectives(price=0.3, comfort=0.2, vibe_fit=0.4, travel_time=0.1),
        assumptions=[],
    )
    fields.update(overrides)
    return TripRequest(**fields)


@pytest.fixture
def today() -> date:
    return TODAY
