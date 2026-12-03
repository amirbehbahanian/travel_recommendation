"""Step 6 (LLM): write the human text around options that code already chose and priced."""

import json

from trip_agent.llm import parse_structured
from trip_agent.pipeline.ranking import ScoredCandidate
from trip_agent.pipeline.validate import ResolvedTrip
from trip_agent.prompts import load_prompt
from trip_agent.schemas.llm_outputs import ComposedText


def compose_text(request_text: str, trip: ResolvedTrip, chosen: list[ScoredCandidate], known_caveats: list[str]) -> ComposedText:
    options = [
        {
            "option_number": i,
            "city": s.candidate.city.name,
            "shortlist_reason": s.candidate.pick.why,
            "transport": s.candidate.transport.description,
            "transport_usd": s.candidate.transport.total_usd,
            "hotel": f"{s.candidate.hotel.hotel.name} ({s.candidate.hotel.hotel.stars} stars, rating {s.candidate.hotel.hotel.rating})",
            "hotel_amenities": s.candidate.hotel.hotel.amenities,
            "hotel_usd": s.candidate.hotel.total_usd,
            "est_daily_spend_usd": s.candidate.daily_spend_usd,
            "total_usd": round(s.candidate.total_usd, 2),
            "budget_status": s.budget_status,
        }
        for i, s in enumerate(chosen, 1)
    ]
    payload = {
        "request": request_text,
        "dates": f"{trip.start} to {trip.end} ({trip.nights} nights)",
        "travelers": {"adults": trip.adults, "children": trip.children},
        "budget": trip.request.budget.model_dump() if trip.request.budget else None,
        "assumptions": trip.assumptions,
        "known_caveats": known_caveats,
        "options": options,
    }
    return parse_structured(load_prompt("compose"), json.dumps(payload, indent=2), ComposedText)
