"""
src/state.py
────────────
AgentState — the single mutable object that flows through the LangGraph.

Design notes
------------
* `total=False` so every key is optional — nodes return *partial* dicts and
  LangGraph merges them into the running state.
* Keys annotated with `Annotated[list, add]` use the `add` reducer so that
  parallel nodes (weather + images) can *both* append without overwriting.
* All other keys use last-write-wins semantics, which is fine because only one
  node ever writes each of them.
"""
from __future__ import annotations

from operator import add
from typing import Annotated, Literal

from langchain_core.messages import BaseMessage

from src.schemas import ForecastDay, TravelResponse


class AgentState(dict):  # TypedDict-style but subclassing dict for LangGraph compat
    """Full state schema passed between every node in the graph."""

    # ── inputs ────────────────────────────────────────────────────────────────
    user_query: str                              # raw text from the user
    thread_id: str                               # per-session ID for checkpointer

    # ── routing ───────────────────────────────────────────────────────────────
    city: str | None                             # any geographic entity name
    location_type: str                           # city | country | state | region | …
    route: Literal["vector", "web", "weather_only"]
    is_followup: bool

    # ── retrieval ─────────────────────────────────────────────────────────────
    retrieved_chunks: list[str]                  # from ChromaDB
    web_results: list[dict]                      # raw DDG/Tavily payload
    city_summary: str | None

    # ── parallel fetch ────────────────────────────────────────────────────────
    weather_forecast: list[ForecastDay] | None
    image_urls: list[str] | None

    # ── LLM conversation (for manual tool loop — Distinction 1) ───────────────
    messages: Annotated[list[BaseMessage], add]  # reducer: append, never overwrite

    # ── final ─────────────────────────────────────────────────────────────────
    final_response: TravelResponse | None
    errors: Annotated[list[dict], add]           # non-fatal errors accumulate


# Convenience: default empty state so callers can do {**EMPTY_STATE, "user_query": q}
EMPTY_STATE: dict = {
    "user_query": "",
    "thread_id": "",
    "city": None,
    "location_type": "city",
    "route": "web",
    "is_followup": False,
    "retrieved_chunks": [],
    "web_results": [],
    "city_summary": None,
    "weather_forecast": None,
    "image_urls": None,
    "messages": [],
    "final_response": None,
    "errors": [],
}
