from datetime import date

from conftest import make_request

from trip_agent.pipeline.validate import QUESTIONS, ResolvedTrip, validate
from trip_agent.schemas.request import Budget
from trip_agent.schemas.response import NeedsClarificationResponse, NotCoveredResponse


def test_complete_request_resolves(today):
    trip = validate(make_request(), today)
    assert isinstance(trip, ResolvedTrip)
    assert trip.start.month == 2 and trip.start.year == 2027 and trip.nights == 7
    assert trip.origin.id == "new_york"


def test_cheap_alone_asks_four_questions(today):
    r = validate(make_request(origin=None, month=None, nights=None, adults=None, trip_type=None, vibe=[]), today)
    assert isinstance(r, NeedsClarificationResponse)
    assert r.questions == [QUESTIONS[k] for k in ("origin", "timing", "travelers", "trip_kind")]


def test_missing_traveller_count_asks(today):
    r = validate(make_request(adults=None), today)
    assert isinstance(r, NeedsClarificationResponse) and r.questions == [QUESTIONS["travelers"]]


def test_missing_origin_asks(today):
    r = validate(make_request(origin=None), today)
    assert isinstance(r, NeedsClarificationResponse) and len(r.questions) == 1


def test_uncovered_city_wins_over_missing_fields(today):
    r = validate(make_request(destinations=["Reykjavik"], month=None), today)
    assert isinstance(r, NotCoveredResponse) and r.uncovered == ["Reykjavik"]


def test_budget_excluding_flights_with_named_destination_needs_no_origin(today):
    req = make_request(
        origin=None, destinations=["Tokyo"], month=11, nights=8,
        budget=Budget(amount_usd=6000, scope="excluding_flights", strictness="hard"),
    )
    trip = validate(req, today)
    assert isinstance(trip, ResolvedTrip) and not trip.needs_transport


def test_exact_dates_without_year_move_to_the_future(today):
    trip = validate(make_request(start_date="2026-10-13", end_date="2026-10-18", month=10), today)
    assert trip.start == date(2027, 10, 13) and trip.end == date(2027, 10, 18)


def test_spring_break_and_default_nights(today):
    trip = validate(make_request(month=None, timing_hint="spring break", nights=None), today)
    assert trip.start.month == 3 and trip.nights == 5
    assert any("5 nights" in a for a in trip.assumptions)
