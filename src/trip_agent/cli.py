"""Command line: uv run trip-idea "Relaxing beach week in February..." [--pretty]"""

import argparse
import sys

from trip_agent.agent import DEFAULT_SHORTLIST_SIZE, plan_trip
from trip_agent.pipeline.ranking import STRATEGIES
from trip_agent.schemas.response import OkResponse, TripIdeaResponse


def render_pretty(r: TripIdeaResponse) -> str:
    if not isinstance(r, OkResponse):
        lines = [f"[{r.status}] {r.message}"]
        lines += [f"  - {q}" for q in getattr(r, "questions", [])]
        return "\n".join(lines)
    lines = [r.request_summary, f"{r.dates.start} to {r.dates.end} ({r.dates.nights} nights), {r.travelers} travellers", ""]
    for i, o in enumerate(r.options, 1):
        lines += [
            f"{i}. {o.destination.name}, {o.destination.country}  ~${o.cost.total_usd:,.0f} ({o.budget_status})",
            f"   {o.transport.description}: ${o.transport.total_usd:,.0f}",
            f"   {o.hotel.name} ({o.hotel.stars}*, {o.hotel.rating}): ${o.hotel.total_usd:,.0f}",
            f"   Est. food & activities: ${o.cost.est_daily_spend_usd:,.0f}",
            f"   {o.why}",
            "",
        ]
    lines += ["Assumptions:"] + [f"  - {a}" for a in r.assumptions]
    lines += ["Caveats:"] + [f"  - {c}" for c in r.caveats]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Suggest a trip from one natural-language request.")
    parser.add_argument("request", help="The travel request, in quotes.")
    parser.add_argument("--pretty", action="store_true", help="Print a readable summary instead of JSON.")
    parser.add_argument("--strategy", choices=STRATEGIES, default="best_per_destination")
    parser.add_argument("--shortlist-size", type=int, default=DEFAULT_SHORTLIST_SIZE, help="Cities to price before picking 3.")
    args = parser.parse_args()

    response = plan_trip(args.request, strategy=args.strategy, shortlist_size=args.shortlist_size)
    print(render_pretty(response) if args.pretty else response.model_dump_json(indent=2))
    sys.exit(1 if response.status == "error" else 0)


if __name__ == "__main__":
    main()
