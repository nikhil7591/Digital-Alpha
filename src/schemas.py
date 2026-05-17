"""
src/schemas.py
──────────────
All Pydantic models used as I/O contracts throughout the system.
The UI consumes *only* TravelResponse — never raw strings.

Location handling
─────────────────
RouterDecision.city holds ANY geographic entity, not just cities:
  city      → "Paris", "Mumbai", "New York"
  country   → "India", "Japan", "France"
  state     → "Maharashtra", "Rajasthan", "California"
  region    → "Himalayas", "Tuscany", "Patagonia"
  district  → "Leh", "Coorg", "Wayanad"
  landmark  → "Taj Mahal area", "Swiss Alps"
  other     → anything else that is geographically meaningful
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator

# ── Location type alias ───────────────────────────────────────────────────────
LocationType = Literal[
    "city", "country", "state", "region", "district", "landmark", "other"
]

# ── Weather ───────────────────────────────────────────────────────────────────

class ForecastDay(BaseModel):
    """One day of weather data."""

    date: date
    temp_min_c: float = Field(..., description="Minimum temperature in Celsius")
    temp_max_c: float = Field(..., description="Maximum temperature in Celsius")
    condition: str    = Field(..., description="Human-readable weather condition")
    humidity_pct: int = Field(..., ge=0, le=100, description="Relative humidity %")
    wind_kph: float   = Field(..., ge=0, description="Wind speed in km/h")

    @field_validator("temp_max_c")
    @classmethod
    def max_above_min(cls, v: float, info) -> float:  # noqa: ANN001
        mn = info.data.get("temp_min_c")
        if mn is not None and v < mn:
            return mn  # swap silently — degrade gracefully
        return v


# ── Images ────────────────────────────────────────────────────────────────────

class TravelImage(BaseModel):
    """A single travel photo."""
    url: HttpUrl
    photographer: str | None = None
    alt_text: str | None     = None


# ── Router decision ───────────────────────────────────────────────────────────

class RouterDecision(BaseModel):
    """
    Structured output from the router LLM call.

    `city` is kept as the field name for backward compatibility with the rest
    of the codebase, but it holds ANY geographic entity (country, state,
    city, region, district, or landmark).
    """
    city: str = Field(
        ...,
        description=(
            "The geographic entity extracted from the query. "
            "Can be a city, country, state, region, district, or landmark."
        ),
    )
    location_type: LocationType = Field(
        default="city",
        description="Type of geographic entity",
    )
    intent: Literal["overview", "weather_question", "image_question"] = Field(
        ..., description="Primary intent of the user query"
    )


# ── Vector retrieval ──────────────────────────────────────────────────────────

class VectorChunk(BaseModel):
    text: str
    metadata: dict = Field(default_factory=dict)


class VectorResult(BaseModel):
    top_score: float = 0.0
    chunks: list[VectorChunk] = Field(default_factory=list)


# ── Web search ────────────────────────────────────────────────────────────────

class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str


class WebSearchResult(BaseModel):
    answer: str | None = None
    results: list[SearchResult] = Field(default_factory=list)


# ── Error envelope ────────────────────────────────────────────────────────────

class ToolError(BaseModel):
    node: str
    code: str
    msg: str
    retriable: bool = False


# ── Final response (stable public API consumed by app.py) ─────────────────────

class TravelResponse(BaseModel):
    """The single object the Streamlit UI renders."""

    city: str  # holds any location name (city, country, state, etc.)
    city_summary: str = Field(
        ...,
        min_length=80,
        max_length=1500,
        description="Vivid 150–300 word travel/geographic summary",
    )
    weather_forecast: list[ForecastDay] = Field(
        ..., min_length=1, max_length=7,
        description="Up to 7 days of forecast data",
    )
    image_urls: list[str] = Field(
        ..., min_length=1, max_length=8,
        description="Photo URLs for the gallery",
    )
    source: Literal["vector_store", "web_search"] = Field(
        ..., description="Which knowledge source was used"
    )
    generated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="UTC timestamp of generation",
    )
