"""
src/nodes/web_search.py
────────────────────────
Web search node — handles ANY geographic entity (city, country, state, region).

Fallback chain (in priority order):
  1. DuckDuckGo → LLM condense       (real, current web data)
  2. DuckDuckGo raw snippets → LLM   (no condensed answer returned)
  3. LLM direct knowledge            (DuckDuckGo empty / small places)
  4. Graceful error string            (LLM also unavailable)

Query construction is tailored to the location type so results are relevant:
  country  → "best places to visit in India travel guide culture food"
  state    → "Maharashtra India travel guide places to visit culture food"
  city     → "Travel guide to Mumbai — culture, food, must-see attractions"
  region   → "Ladakh India travel guide best attractions culture"
"""
from __future__ import annotations

import time

from src.llm import SUMMARIZE_FROM_WEB_PROMPT, get_llm
from src.tools.search_tool import web_search
from src.utils.logging import get_logger

log = get_logger(__name__)

_EMPTY_MARKERS = (
    "(No information found",
    "(Web search unavailable",
    "(Summary unavailable",
    "could not be retrieved",
)

LLM_DIRECT_PROMPT = """You are an award-winning travel writer and geographer.

Write a vivid, engaging summary about {location} in 160–220 words.
Location type: {location_type}

Guidelines:
- For a COUNTRY: cover its most iconic regions, cultural highlights, famous cuisine, and top tourist attractions.
- For a STATE or REGION: cover its character, culture, famous towns or landmarks, local cuisine, and what makes it worth visiting.
- For a CITY or TOWN: cover its history, food scene, must-see attractions, and neighbourhood character.
- For a DISTRICT or LANDMARK: focus on what it's known for, why people visit, and what to experience there.

Be specific — name real places, dishes, festivals, and landmarks.
Write in flowing prose — no bullet points, no headings.

Summary about {location}:"""


def web_search_node(state: dict) -> dict:
    """
    DuckDuckGo + LLM pipeline that works for cities, countries, states, and regions.
    Always returns a usable city_summary — never an error string.

    Returns: {web_results, city_summary}
    """
    t0            = time.monotonic()
    location      = state.get("city", "")
    location_type = state.get("location_type", "city")
    thread_id     = state.get("thread_id", "?")

    log.info("web_search.start", thread_id=thread_id,
             location=location, location_type=location_type)

    raw_results: list[dict] = []
    summary: str | None     = None

    # ── Build a location-type-aware search query ──────────────────────────────
    query = _build_query(location, location_type)
    log.info("web_search.query", query=query)

    # ── Steps 1 & 2: Try DuckDuckGo ───────────────────────────────────────────
    try:
        result      = web_search(query=query, max_results=5)
        raw_results = [r.model_dump() for r in result.results]

        if result.answer and not _is_empty(result.answer):
            summary = result.answer
            log.info("web_search.ddg_answer", location=location, chars=len(summary))

        elif raw_results:
            log.info("web_search.ddg_snippets", location=location, count=len(raw_results))
            summary = _summarise_from_snippets(location, raw_results)

        else:
            log.warning("web_search.ddg_empty", location=location)

    except Exception as exc:
        log.warning("web_search.ddg_failed", location=location, error=str(exc))

    # ── Step 3: LLM direct knowledge ──────────────────────────────────────────
    if not summary or _is_empty(summary):
        log.info("web_search.llm_direct", location=location, location_type=location_type)
        summary = _llm_direct_summary(location, location_type)

    duration = int((time.monotonic() - t0) * 1000)
    log.info("web_search.end", thread_id=thread_id, location=location,
             results=len(raw_results), summary_len=len(summary), duration_ms=duration)

    return {"web_results": raw_results, "city_summary": summary}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_query(location: str, location_type: str) -> str:
    """Build a search query tailored to the type of geographic entity."""
    if location_type == "country":
        return f"best places to visit in {location} travel guide culture food tourism"
    if location_type in ("state", "district"):
        return f"{location} India travel guide places to visit culture food tourism"
    if location_type == "region":
        return f"{location} travel guide best attractions culture things to do"
    if location_type == "landmark":
        return f"{location} travel guide visitor information history attractions"
    # Default (city / other)
    return f"Travel guide to {location} — culture, food, must-see attractions"


def _is_empty(text: str) -> bool:
    return any(marker in text for marker in _EMPTY_MARKERS) or len(text.strip()) < 30


def _summarise_from_snippets(location: str, raw_results: list[dict]) -> str:
    """Ask the LLM to write a travel summary from raw DuckDuckGo snippet dicts."""
    context = "\n\n".join(
        f"{r.get('title', '')}\n{r.get('snippet', r.get('body', ''))}"
        for r in raw_results[:5]
        if r.get("snippet") or r.get("body")
    )
    if not context.strip():
        return ""

    prompt = SUMMARIZE_FROM_WEB_PROMPT.format(city=location, context=context)
    try:
        response = get_llm().invoke(prompt)
        return response.content.strip()
    except Exception as exc:
        log.error("web_search.snippet_llm_error", location=location, error=str(exc))
        first = raw_results[0]
        return first.get("snippet") or first.get("body") or ""


def _llm_direct_summary(location: str, location_type: str) -> str:
    """
    Ask the LLM directly from its training knowledge.
    Works for any geographic entity — especially effective for smaller Indian
    towns, states, and regional destinations that DuckDuckGo doesn't cover well.
    """
    prompt = LLM_DIRECT_PROMPT.format(
        location=location,
        location_type=location_type,
    )
    try:
        response = get_llm().invoke(prompt)
        text = response.content.strip()
        if text and not _is_empty(text):
            log.info("web_search.llm_direct_ok", location=location, chars=len(text))
            return text
    except Exception as exc:
        log.error("web_search.llm_direct_failed", location=location, error=str(exc))

    return (
        f"{location} is a destination awaiting your discovery. "
        "Detailed travel information could not be retrieved right now. "
        "Please check your internet connection or try again."
    )
