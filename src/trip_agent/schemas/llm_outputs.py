"""Intermediate schemas the LLM fills inside the pipeline (not part of the public response)."""

from pydantic import BaseModel, Field


class ShortlistedCity(BaseModel):
    city_id: str = Field(description="An id from the supported city list.")
    vibe_fit: float = Field(description="0-1: how well this city matches the request.")
    why: str = Field(description="One or two sentences, grounded in the search findings.")
    source_urls: list[str] = Field(description="URLs from the search results that support this pick.")


class Shortlist(BaseModel):
    cities: list[ShortlistedCity]


class OptionText(BaseModel):
    option_number: int = Field(description="The option_number from the input this text belongs to.")
    why: str = Field(description="2-3 sentences on why this option fits, citing its real numbers.")


class ComposedText(BaseModel):
    request_summary: str = Field(description="One sentence restating what the user asked for.")
    options: list[OptionText]
    caveats: list[str] = Field(description="Honest warnings: budget pressure, assumptions, weather, mock prices, ...")
