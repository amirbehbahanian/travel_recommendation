"""Step 1 (LLM): free text -> TripRequest."""

from datetime import date

from trip_agent.llm import parse_structured
from trip_agent.prompts import load_prompt
from trip_agent.schemas.request import TripRequest


def extract_request(text: str, today: date) -> TripRequest:
    return parse_structured(load_prompt("extract", today=today.isoformat()), text, TripRequest)
