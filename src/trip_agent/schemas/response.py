"""The public output contract: one TripIdeaResponse per request, discriminated by `status`."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter


class Destination(BaseModel):
    id: str
    name: str
    country: str


class TransportChoice(BaseModel):
    mode: Literal["flight", "train", "none"]
    description: str
    stops: int | None = None
    hours_each_way: float | None = None
    total_usd: float


class HotelChoice(BaseModel):
    name: str
    stars: int
    rating: float
    amenities: list[str]
    avg_nightly_usd: float
    nights: int
    rooms: int
    total_usd: float


class CostBreakdown(BaseModel):
    transport_usd: float
    hotel_usd: float
    transport_plus_hotel_usd: float = Field(description="Bookable cost, without the spending estimate.")
    est_daily_spend_usd: float = Field(description="Rough food/activities estimate, not a quote.")
    total_usd: float


class TripOption(BaseModel):
    destination: Destination
    why: str
    vibe_fit: float
    transport: TransportChoice
    hotel: HotelChoice
    cost: CostBreakdown
    budget_status: Literal["within", "over", "no_budget"]
    score: float
    score_breakdown: dict[str, float]


class BudgetCheck(BaseModel):
    limit_usd: float
    scope: str
    strictness: str
    compared_amount: Literal["total", "total_excluding_transport", "hotel_avg_nightly"]
    all_options_within: bool


class TravelDates(BaseModel):
    start: date
    end: date
    nights: int


class Party(BaseModel):
    adults: int
    child_ages: list[int]
    summary: str = Field(description="Plain-English statement of who the trip is planned for.")


class OkResponse(BaseModel):
    status: Literal["ok"] = "ok"
    request_summary: str
    dates: TravelDates
    travelers: int
    party: Party
    options: list[TripOption]
    budget_check: BudgetCheck | None
    assumptions: list[str]
    caveats: list[str]
    sources: list[str]


class NeedsClarificationResponse(BaseModel):
    status: Literal["needs_clarification"] = "needs_clarification"
    message: str
    questions: list[str]
    understood: dict


class NotCoveredResponse(BaseModel):
    status: Literal["not_covered"] = "not_covered"
    message: str
    uncovered: list[str]
    covered_examples: list[str]


class ErrorResponse(BaseModel):
    status: Literal["error"] = "error"
    kind: str
    message: str


TripIdeaResponse = Annotated[
    OkResponse | NeedsClarificationResponse | NotCoveredResponse | ErrorResponse,
    Field(discriminator="status"),
]
response_adapter: TypeAdapter[TripIdeaResponse] = TypeAdapter(TripIdeaResponse)
