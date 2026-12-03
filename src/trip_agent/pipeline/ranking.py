"""Step 5 (code): brute-force scoring of every transport x hotel combination.

With 3-5 cities x a few transport options x a few hotels there are at most a few
hundred combinations, so enumerating all of them is exact and takes milliseconds.

score = sum(weight_i * component_i) - over_budget_penalty, every component in [0, 1]:
  price       cheapest compared amount / this compared amount
  comfort     stars, guest rating and walkability
  vibe_fit    from the shortlist step
  travel_time fastest transport / this transport
Weights are the user's objectives from the extraction step, normalized to sum to 1.
"""

from dataclasses import dataclass, field
from typing import Literal

from trip_agent.pipeline.pricing import Candidate
from trip_agent.pipeline.validate import ResolvedTrip
from trip_agent.schemas.request import Budget, Objectives

Strategy = Literal["best_per_destination", "top10_diverse"]
STRATEGIES: tuple[Strategy, ...] = ("best_per_destination", "top10_diverse")
DEFAULT_WEIGHTS = Objectives(price=0.3, comfort=0.2, vibe_fit=0.4, travel_time=0.1)
OVER_BUDGET_PENALTY_PER_UNIT = 0.5  # score lost per 100% over budget
MAX_OVER_BUDGET_PENALTY = 0.3
TOP_POOL = 10


@dataclass
class ScoredCandidate:
    candidate: Candidate
    score: float
    breakdown: dict[str, float]
    budget_status: Literal["within", "over", "no_budget"]


@dataclass
class RankingResult:
    ranked: list[ScoredCandidate]
    caveats: list[str] = field(default_factory=list)


def compared_amount(c: Candidate, budget: Budget) -> float:
    """The number the budget is compared with, depending on the budget's scope."""
    if budget.scope == "all_in":
        return c.total_usd
    if budget.scope == "transport_and_hotel":
        return c.transport.total_usd + c.hotel.total_usd
    if budget.scope == "excluding_flights":
        return c.total_usd - c.transport.total_usd
    return c.hotel.avg_nightly_usd


def normalized_weights(obj: Objectives) -> dict[str, float]:
    raw = obj.model_dump()
    total = sum(max(0.0, v) for v in raw.values())
    if total <= 0:
        raw, total = DEFAULT_WEIGHTS.model_dump(), 1.0
    return {k: max(0.0, v) / total for k, v in raw.items()}


def _comfort(c: Candidate, preferred: list[str]) -> float:
    """Stars 40%, rating 25%, walkability 15%, share of preferred amenities 20% (full marks if none preferred)."""
    h = c.hotel.hotel
    preferred_share = sum(a in h.amenities for a in preferred) / len(preferred) if preferred else 1.0
    return (
        0.4 * (h.stars - 3) / 2
        + 0.25 * min(1.0, max(0.0, (h.rating - 3.5) / 1.4))
        + 0.15 * h.walkability / 10
        + 0.2 * preferred_share
    )


def score_candidates(candidates: list[Candidate], trip: ResolvedTrip) -> RankingResult:
    if not candidates:
        return RankingResult(ranked=[])
    budget = trip.request.budget
    caveats: list[str] = []
    pool = candidates
    penalty_cap = MAX_OVER_BUDGET_PENALTY
    if budget and budget.strictness == "hard":
        within = [c for c in candidates if compared_amount(c, budget) <= budget.amount_usd]
        if within:
            pool = within
        else:
            # Nothing fits: uncap the penalty so the options closest to the budget win.
            penalty_cap = float("inf")
            caveats.append(
                f"Nothing I found fits your ${budget.amount_usd:,.0f} budget, so these are the closest options and they go over."
            )

    weights = normalized_weights(trip.request.objectives)
    amount = (lambda c: compared_amount(c, budget)) if budget else (lambda c: c.total_usd)
    cheapest = min(amount(c) for c in pool)
    hours = [c.transport.hours_each_way for c in pool if c.transport.hours_each_way]
    fastest = min(hours) if hours else None

    ranked = []
    for c in pool:
        parts = {
            "price": cheapest / amount(c) if amount(c) > 0 else 1.0,
            "comfort": _comfort(c, trip.request.preferred_amenities),
            "vibe_fit": c.pick.vibe_fit,
            "travel_time": (fastest / c.transport.hours_each_way) if fastest and c.transport.hours_each_way else 1.0,
        }
        score = sum(weights[k] * v for k, v in parts.items())
        status: Literal["within", "over", "no_budget"] = "no_budget"
        if budget:
            over = amount(c) / budget.amount_usd - 1
            status = "over" if over > 0 else "within"
            if over > 0:
                penalty = min(penalty_cap, OVER_BUDGET_PENALTY_PER_UNIT * over)
                parts["over_budget_penalty"] = -penalty
                score -= penalty
        ranked.append(ScoredCandidate(c, round(score, 4), {k: round(v, 3) for k, v in parts.items()}, status))
    ranked.sort(key=lambda s: s.score, reverse=True)
    return RankingResult(ranked=ranked, caveats=caveats)


def select(ranked: list[ScoredCandidate], strategy: Strategy, k: int = 3) -> list[ScoredCandidate]:
    """Pick k options from an already-sorted list.

    best_per_destination: the best combination of each city, then the top k cities.
    top10_diverse: take the top 10 overall, then greedily prefer cities not yet chosen.
    Both fill any remaining slots (fewer than k cities) with the next best combinations
    that use a hotel not already shown, so a single-destination request still gets k options.
    """
    pool = ranked if strategy == "best_per_destination" else ranked[:TOP_POOL]
    chosen: list[ScoredCandidate] = []
    for s in pool:
        if s.candidate.city.id not in {c.candidate.city.id for c in chosen}:
            chosen.append(s)
    chosen = chosen[:k]
    for s in ranked:
        if len(chosen) >= k:
            break
        if s.candidate.hotel.hotel.id not in {c.candidate.hotel.hotel.id for c in chosen}:
            chosen.append(s)
    return sorted(chosen, key=lambda s: s.score, reverse=True)
