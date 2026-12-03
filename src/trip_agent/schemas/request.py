"""What the extraction step pulls out of the user's free-text request."""

from typing import Literal

from pydantic import BaseModel, Field

Amenity = Literal["pool", "beach_access", "spa", "gym", "family_friendly", "adults_only", "boutique", "breakfast_included"]


class Budget(BaseModel):
    amount_usd: float = Field(description="Total budget in USD for the whole group (or per night if scope is hotel_per_night).")
    scope: Literal["transport_and_hotel", "all_in", "excluding_flights", "hotel_per_night"] = Field(
        description="transport_and_hotel = plain total budget; all_in = user said all-in/everything (includes food and activities); "
        "excluding_flights = everything but transport; hotel_per_night = nightly hotel cap."
    )
    strictness: Literal["hard", "flag_if_over"] = Field(
        description="hard = must not exceed; flag_if_over = flexible, just warn when exceeded."
    )


class Objectives(BaseModel):
    """Relative importance of each goal, 0-1 each. They are normalized in code."""

    price: float = Field(description="How much the user cares about a low total price.")
    comfort: float = Field(description="Hotel quality: stars, rating, nice amenities.")
    vibe_fit: float = Field(description="How well the destination matches the requested vibe/features.")
    travel_time: float = Field(description="Short travel time, few stops.")


class TripRequest(BaseModel):
    origin: str | None = Field(description="Departure city or airport code exactly as the user implied it, else null.")
    start_date: str | None = Field(description="ISO date YYYY-MM-DD if the user gave exact dates, else null.")
    end_date: str | None = Field(description="ISO date YYYY-MM-DD if the user gave exact dates, else null.")
    month: int | None = Field(description="1-12 if the user named a month or season but not exact dates.")
    timing_hint: str | None = Field(description="Free-text timing like 'spring break', 'long weekend', 'after Oct 13'.")
    nights: int | None = Field(description="Trip length in nights if stated or clearly implied ('week' = 7, 'long weekend' = 3).")
    adults: int | None = Field(description="Number of adults if stated or implied ('two of us', 'anniversary' = 2).")
    child_ages: list[int] = Field(description="Ages of children travelling, empty if none.")
    budget: Budget | None
    min_hotel_stars: int | None = Field(description="3, 4 or 5 if the user asked for a hotel level ('nice hotel' = 4).")
    required_amenities: list[Amenity] = Field(description="Must-haves only; hotels without them are excluded.")
    preferred_amenities: list[Amenity] = Field(description="Nice-to-haves; they raise a hotel's comfort score.")
    max_stops: int | None = Field(description="Maximum flight stops if the user said so ('nonstop' = 0).")
    transport_already_booked: bool = Field(description="True if the user already has their transport to the trip's base.")
    destinations: list[str] = Field(description="Destinations the user explicitly asked for. Empty if they want suggestions.")
    near: str | None = Field(description="City the trip should be near ('somewhere near Lisbon' -> 'Lisbon').")
    excluded_places: list[str] = Field(description="Places the user does not want (e.g. 'hated Santorini').")
    trip_type: str | None = Field(description="Short label, e.g. 'beach', 'city break', 'family', 'romantic'.")
    vibe: list[str] = Field(description="Mood words: relaxing, romantic, not touristy, ...")
    features: list[str] = Field(description="Concrete wants: walkable, great food, pool, ...")
    objectives: Objectives
    assumptions: list[str] = Field(description="Every guess you made while filling the fields, in plain English.")
