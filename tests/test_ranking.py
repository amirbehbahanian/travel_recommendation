from conftest import make_request

from trip_agent.pipeline.pricing import price_candidates
from trip_agent.pipeline.ranking import score_candidates, select
from trip_agent.pipeline.validate import validate
from trip_agent.schemas.llm_outputs import ShortlistedCity
from trip_agent.schemas.request import Budget

PICKS = [
    ShortlistedCity(city_id="cancun", vibe_fit=0.9, why="", source_urls=[]),
    ShortlistedCity(city_id="punta_cana", vibe_fit=0.8, why="", source_urls=[]),
    ShortlistedCity(city_id="miami", vibe_fit=0.6, why="", source_urls=[]),
]


def _ranked(today, **overrides):
    trip = validate(make_request(**overrides), today)
    candidates, _ = price_candidates(trip, PICKS)
    return trip, candidates, score_candidates(candidates, trip)


def test_every_combination_is_scored(today):
    _, candidates, result = _ranked(today)
    assert len(result.ranked) == len(candidates) > 0
    assert result.ranked == sorted(result.ranked, key=lambda s: s.score, reverse=True)


def test_hard_budget_filters_combinations(today):
    budget = Budget(amount_usd=4500, scope="all_in", strictness="hard")
    _, candidates, result = _ranked(today, budget=budget)
    assert result.ranked and not result.caveats
    assert len(result.ranked) < len(candidates)  # some combinations were filtered out
    # "within" is judged on the same total the user sees, spending estimate included
    assert all(s.candidate.total_usd <= 4500 and s.budget_status == "within" for s in result.ranked)


def test_impossible_budget_degrades_with_caveat(today):
    budget = Budget(amount_usd=100, scope="all_in", strictness="hard")
    _, _, result = _ranked(today, budget=budget)
    assert result.ranked and all(s.budget_status == "over" for s in result.ranked)
    assert result.caveats
    # with nothing affordable, the winner per city should be its cheapest combination
    for s in select(result.ranked, "best_per_destination"):
        same_city = [c for c in result.ranked if c.candidate.city.id == s.candidate.city.id]
        assert s.candidate.total_usd == min(c.candidate.total_usd for c in same_city)


def test_best_per_destination_gives_distinct_cities(today):
    _, _, result = _ranked(today)
    chosen = select(result.ranked, "best_per_destination")
    assert len({s.candidate.city.id for s in chosen}) == 3


def test_single_destination_still_gets_three_distinct_hotels(today):
    trip = validate(make_request(destinations=["Cancun"]), today)
    candidates, _ = price_candidates(trip, PICKS[:1])
    chosen = select(score_candidates(candidates, trip).ranked, "best_per_destination")
    assert len(chosen) == 3 and len({s.candidate.hotel.hotel.id for s in chosen}) == 3


def test_preferred_amenities_raise_comfort_without_filtering(today):
    _, plain_candidates, plain = _ranked(today)
    _, pref_candidates, pref = _ranked(today, preferred_amenities=["spa"])
    assert len(plain_candidates) == len(pref_candidates)  # nothing filtered out
    plain_comfort = {s.candidate.hotel.hotel.id: s.breakdown["comfort"] for s in plain.ranked}
    seen = {True: 0, False: 0}
    for s in pref.ranked:
        has_spa = "spa" in s.candidate.hotel.hotel.amenities
        expected = plain_comfort[s.candidate.hotel.hotel.id] - (0 if has_spa else 0.2)
        assert abs(s.breakdown["comfort"] - expected) < 0.002
        seen[has_spa] += 1
    assert seen[True] and seen[False]


def test_top10_diverse_prefers_distinct_cities_within_top10(today):
    _, _, result = _ranked(today)
    chosen = select(result.ranked, "top10_diverse")
    assert len(chosen) == 3
    assert all(s in result.ranked[:10] for s in chosen)
