"""
src/nodes/output_builder.py
────────────────────────────
Output builder node — the graph's final stop before END.

Fuses city_summary + weather_forecast + image_urls into a validated
TravelResponse Pydantic object using LLM structured output.

If structured output fails (rare), falls back to constructing TravelResponse
directly from state values — so the UI always gets a valid object.
"""
from __future__ import annotations

import time
from datetime import datetime

from langchain_core.exceptions import OutputParserException

from src.llm import OUTPUT_BUILDER_PROMPT, get_llm
from src.schemas import ForecastDay, TravelResponse
from src.utils.logging import get_logger

log = get_logger(__name__)


def output_builder_node(state: dict) -> dict:
    """
    Build the final TravelResponse from accumulated state.

    Returns: {final_response: TravelResponse}
    """
    t0        = time.monotonic()
    city      = state.get("city", "Unknown")
    thread_id = state.get("thread_id", "?")

    log.info("output_builder.start", thread_id=thread_id, city=city)

    summary   = state.get("city_summary") or "A fascinating city worth exploring."
    forecast  = state.get("weather_forecast") or []
    images    = state.get("image_urls") or []
    route     = state.get("route", "web")
    source    = "vector_store" if route == "vector" else "web_search"
    now_str   = datetime.utcnow().isoformat() + "Z"

    # ── Attempt 1: LLM structured output ─────────────────────────────────────
    try:
        response = _build_via_llm(
            city=city,
            summary=summary,
            forecast=forecast,
            images=images,
            source=source,
            now_str=now_str,
        )
        log.info(
            "output_builder.end",
            thread_id=thread_id,
            city=city,
            method="llm",
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return {"final_response": response}

    except (OutputParserException, Exception) as exc:
        log.warning(
            "output_builder.llm_failed",
            thread_id=thread_id,
            error=str(exc),
            fallback="direct_construct",
        )

    # ── Fallback: build directly from state (no LLM needed) ──────────────────
    response = _build_directly(
        city=city,
        summary=summary,
        forecast=forecast,
        images=images,
        source=source,
    )
    log.info(
        "output_builder.end",
        thread_id=thread_id,
        city=city,
        method="direct",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {"final_response": response}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_via_llm(
    city: str,
    summary: str,
    forecast: list,
    images: list[str],
    source: str,
    now_str: str,
) -> TravelResponse:
    """Use LLM with_structured_output to produce a validated TravelResponse."""
    structured_llm = get_llm().with_structured_output(TravelResponse)

    prompt = OUTPUT_BUILDER_PROMPT.format(
        city=city,
        summary=summary,
        weather=_serialise_forecast(forecast),
        images=images,
        source=source,
        generated_at=now_str,
    )

    return structured_llm.invoke(prompt)


def _build_directly(
    city: str,
    summary: str,
    forecast: list,
    images: list[str],
    source: str,
) -> TravelResponse:
    """Construct TravelResponse directly from state data — no LLM needed."""
    # Ensure summary meets min_length
    if len(summary) < 80:
        summary = (
            f"{city} is a remarkable destination with a rich history and vibrant culture. "
            + summary
        )

    # Guarantee at least one forecast day so the chart renders
    if not forecast:
        from src.tools.mock_tools import mock_weather
        forecast = mock_weather(city, days=3)

    # Guarantee at least one image URL
    if not images:
        from src.tools.image_tool import _fallback_images
        images = [str(img.url) for img in _fallback_images(city, 3)]

    # Convert raw dicts → ForecastDay if necessary
    clean_forecast: list[ForecastDay] = []
    for day in forecast:
        if isinstance(day, ForecastDay):
            clean_forecast.append(day)
        elif isinstance(day, dict):
            try:
                clean_forecast.append(ForecastDay(**day))
            except Exception:
                pass

    return TravelResponse(
        city=city,
        city_summary=summary[:1500],
        weather_forecast=clean_forecast or forecast[:7],
        image_urls=images[:8],
        source=source,  # type: ignore[arg-type]
        generated_at=datetime.utcnow(),
    )


def _serialise_forecast(forecast: list) -> str:
    """Convert forecast to a JSON-friendly string for the LLM prompt."""
    import json
    items = []
    for day in forecast:
        if isinstance(day, ForecastDay):
            items.append(day.model_dump())
        elif isinstance(day, dict):
            items.append(day)
    return json.dumps(items, default=str)
