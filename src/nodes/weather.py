"""
src/nodes/weather.py
─────────────────────
Weather node — runs in parallel with images_node.

Calls get_weather() (Open-Meteo, no key needed) and returns a partial state
update. Any error is caught, logged, and appended to state["errors"] so the
rest of the pipeline continues with an empty forecast.
"""
from __future__ import annotations

import time

from src.tools.weather_tool import get_weather
from src.utils.logging import get_logger

log = get_logger(__name__)


def weather_node(state: dict) -> dict:
    """
    Fetch 7-day weather forecast for state["city"].

    Returns: {weather_forecast}  OR  {weather_forecast: [], errors: [...]}
    """
    t0        = time.monotonic()
    city      = state.get("city", "")
    thread_id = state.get("thread_id", "?")

    log.info("weather.start", thread_id=thread_id, city=city)

    try:
        forecast = get_weather(city=city, days=7)
        log.info(
            "weather.end",
            thread_id=thread_id,
            city=city,
            days=len(forecast),
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return {"weather_forecast": forecast}

    except Exception as exc:
        log.error("weather.error", thread_id=thread_id, city=city, error=str(exc))
        return {
            "weather_forecast": [],
            "errors": [{
                "node":      "weather",
                "code":      "WEATHER_ERROR",
                "msg":       str(exc),
                "retriable": True,
            }],
        }
