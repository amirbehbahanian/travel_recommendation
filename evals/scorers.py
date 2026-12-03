"""Deterministic scorers. Each returns (score in [0, 1] or None if not applicable, list of failure notes).

Dimensions:
  behavior     right status (plan / ask / not covered), and for questions, the right questions
  constraints  the plan honours what the user asked for (dates, travellers, budget, stars, ...)
  grounding    every price in the answer equals a fresh call to the mock tool, and options are distinct
"""

from trip_agent.agent import PipelineTrace
from trip_agent.pipeline.validate import QUESTIONS
from trip_agent.schemas.response import OkResponse
from trip_agent.tools.mock_travel import distance_km, load_cities, search_flights, search_hotels, search_trains

Score = tuple[float | None, list[str]]


def _fraction(results: list[tuple[bool, str]]) -> Score:
    if not results:
        return None, []
    return sum(ok for ok, _ in results) / len(results), [note for ok, note in results if not ok]


def score_behavior(case: dict, trace: PipelineTrace) -> Score:
    got = trace.response.status
    if got != case["expect_status"]:
        detail = getattr(trace.response, "message", "")
        return 0.0, [f"expected {case['expect_status']}, got {got}: {detail}"[:200]]
    topics = case.get("checks", {}).get("questions_about")
    if topics:
        asked = set(trace.response.questions)
        expected = {QUESTIONS[t] for t in topics}
        if asked != expected:
            return 0.5, [f"asked {len(asked)} questions, expected topics {topics}"]
    return 1.0, []


def score_constraints(case: dict, trace: PipelineTrace) -> Score:
    r = trace.response
    if case["expect_status"] != "ok":
        return None, []
    if not isinstance(r, OkResponse):
        return 0.0, ["no plan returned"]
    c = case.get("checks", {})
    cities = load_cities()
    ids = [o.destination.id for o in r.options]
    out: list[tuple[bool, str]] = []

    if "month" in c:
        out.append((r.dates.start.month == c["month"], f"start month {r.dates.start.month} != {c['month']}"))
    if "start_date" in c:
        out.append((r.dates.start.isoformat() == c["start_date"], f"start {r.dates.start} != {c['start_date']}"))
    if "nights" in c:
        out.append((r.dates.nights == c["nights"], f"nights {r.dates.nights} != {c['nights']}"))
    if "travelers" in c:
        out.append((r.travelers == c["travelers"], f"travelers {r.travelers} != {c['travelers']}"))
    if "destination" in c:
        out.append((bool(ids) and set(ids) == {c["destination"]}, f"destinations {ids} != {c['destination']}"))
    if "regions" in c:
        bad = [i for i in ids if cities[i].region not in c["regions"]]
        out.append((not bad, f"outside regions {c['regions']}: {bad}"))
    if "exclude" in c:
        bad = [i for i in ids if i in c["exclude"]]
        out.append((not bad, f"excluded place suggested: {bad}"))
    if "near" in c:
        base = cities[c["near"]["city"]]
        far = [i for i in ids if distance_km(cities[i], base) > c["near"]["max_km"]]
        out.append((not far, f"not near {base.name}: {far}"))
    if "min_stars" in c:
        low = [o.hotel.name for o in r.options if o.hotel.stars < c["min_stars"]]
        out.append((not low, f"hotels below {c['min_stars']} stars: {low}"))
    if "amenities" in c:
        miss = [o.hotel.name for o in r.options if not set(c["amenities"]) <= set(o.hotel.amenities)]
        out.append((not miss, f"hotels missing {c['amenities']}: {miss}"))
    if "max_hotel_nightly" in c:
        pricey = [o.hotel.name for o in r.options if o.hotel.avg_nightly_usd > c["max_hotel_nightly"]]
        out.append((not pricey, f"hotels over ${c['max_hotel_nightly']}/night: {pricey}"))
    if "max_stops" in c:
        stops = [o.transport.stops for o in r.options if o.transport.mode == "flight"]
        out.append((all(s <= c["max_stops"] for s in stops), f"flight stops {stops} > {c['max_stops']}"))
    if c.get("no_transport"):
        modes = [o.transport.mode for o in r.options]
        out.append((all(m == "none" for m in modes), f"transport priced although excluded: {modes}"))
    if "budget" in c:
        b = c["budget"]
        bc = r.budget_check
        out.append((bc is not None and abs(bc.limit_usd - b["amount"]) < 1, f"budget read as {bc and bc.limit_usd}, expected {b['amount']}"))
        if bc is not None and "strictness" in b:
            out.append((bc.strictness == b["strictness"], f"budget strictness {bc.strictness} != {b['strictness']}"))
        if bc is not None and bc.scope == "all_in":  # "within" must agree with the total the user sees
            bad = [o.destination.name for o in r.options if o.budget_status == "within" and o.cost.total_usd > bc.limit_usd]
            out.append((not bad, f"marked 'within' but displayed total above ${bc.limit_usd:,.0f}: {bad}"))
        if bc is not None and not bc.all_options_within:
            flagged = any("budget" in cav.lower() for cav in r.caveats)
            out.append((flagged, "options over budget but no caveat mentions the budget"))
    return _fraction(out)


def _transport_matches(trace: PipelineTrace, option) -> bool:
    t, trip = option.transport, trace.trip
    if t.mode == "none":
        return not trip.needs_transport
    dest = option.destination.id
    if t.mode == "flight":
        found = search_flights(trip.origin.id, dest, trip.start, trip.end, trip.travelers)
    else:
        found = search_trains(trip.origin.id, dest, trip.start, trip.end, trip.travelers)
    return any(abs(f.total_usd - t.total_usd) < 0.01 for f in found)


def _hotel_matches(trace: PipelineTrace, option) -> bool:
    trip = trace.trip
    found = search_hotels(option.destination.id, trip.start, trip.end, rooms=trip.rooms)
    return any(h.hotel.name == option.hotel.name and abs(h.total_usd - option.hotel.total_usd) < 0.01 for h in found)


def score_grounding(case: dict, trace: PipelineTrace) -> Score:
    r = trace.response
    if not isinstance(r, OkResponse):
        return None, []
    cities = load_cities()
    out: list[tuple[bool, str]] = []
    pairs = [(o.destination.id, o.hotel.name) for o in r.options]
    out.append((len(set(pairs)) == len(pairs), f"duplicate options: {pairs}"))
    available = len({(s.candidate.city.id, s.candidate.hotel.hotel.id) for s in trace.ranking.ranked}) if trace.ranking else 3
    expected = min(3, available)  # e.g. Paris has only two 5-star hotels
    out.append((len(r.options) == expected, f"expected {expected} options, got {len(r.options)}"))
    for o in r.options:
        name = o.destination.name
        out.append((o.destination.id in cities, f"{name} not in catalog"))
        out.append((_transport_matches(trace, o), f"{name}: transport price not reproducible from the tool"))
        out.append((_hotel_matches(trace, o), f"{name}: hotel price not reproducible from the tool"))
        total = o.cost.transport_usd + o.cost.hotel_usd + o.cost.est_daily_spend_usd
        core = o.cost.transport_usd + o.cost.hotel_usd
        adds_up = abs(total - o.cost.total_usd) < 0.05 and abs(core - o.cost.transport_plus_hotel_usd) < 0.05
        out.append((adds_up, f"{name}: cost parts don't add up"))
    return _fraction(out)
