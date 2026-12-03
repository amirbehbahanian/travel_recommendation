"""Odd values from the LLM, or empty tool results, must never crash or silently empty the answer."""

from conftest import make_request

from trip_agent.pipeline.pricing import price_candidates
from trip_agent.pipeline.ranking import score_candidates, select
from trip_agent.pipeline.validate import ResolvedTrip, validate
from trip_agent.schemas.llm_outputs import ShortlistedCity
from trip_agent.schemas.request import Budget
from trip_agent.schemas.response import NeedsClarificationResponse
from trip_agent.utils.cache import cached_json

CANCUN = [ShortlistedCity(city_id="cancun", vibe_fit=0.9, why="", source_urls=[])]


def _options(trip: ResolvedTrip):
    candidates, caveats = price_candidates(trip, CANCUN)
    return select(score_candidates(candidates, trip).ranked, "best_per_destination"), caveats


def test_zero_budget_is_ignored_not_divided_by(today):
    trip = validate(make_request(budget=Budget(amount_usd=0, scope="all_in", strictness="hard")), today)
    assert trip.request.budget is None and any("budget" in a for a in trip.assumptions)
    assert _options(trip)[0]


def test_invalid_month_asks_instead_of_crashing(today):
    r = validate(make_request(month=13), today)
    assert isinstance(r, NeedsClarificationResponse)


def test_zero_or_huge_nights_fall_back_to_default(today):
    for bad in (0, -3, 400):
        trip = validate(make_request(nights=bad), today)
        assert trip.nights == 5
        assert _options(trip)[0]


def test_out_of_range_stars_are_clamped(today):
    trip = validate(make_request(min_hotel_stars=7), today)
    assert trip.request.min_hotel_stars == 5
    options, _ = _options(trip)
    assert options and all(o.candidate.hotel.hotel.stars == 5 for o in options)


def test_negative_stops_are_ignored(today):
    trip = validate(make_request(max_stops=-1), today)
    assert trip.request.max_stops is None
    options, _ = _options(trip)
    assert options and all(o.candidate.transport.total_usd > 0 for o in options)


def test_zero_adults_asks_for_traveller_count(today):
    r = validate(make_request(adults=0), today)
    assert isinstance(r, NeedsClarificationResponse) and len(r.questions) == 1


def test_destination_equal_to_origin_needs_no_transport(today):
    trip = validate(make_request(origin="Cancun", destinations=["Cancun"]), today)
    options, caveats = _options(trip)
    assert options and not caveats
    assert all(o.candidate.transport.mode == "none" for o in options)


def test_corrupt_cache_entry_is_recomputed(tmp_path):
    (tmp_path / "k.json").write_text("{not json", encoding="utf-8")
    assert cached_json(tmp_path, "k", lambda: {"ok": 1}) == {"ok": 1}
    assert cached_json(tmp_path, "k", lambda: {"ok": 2}) == {"ok": 1}  # fixed entry is now reused
