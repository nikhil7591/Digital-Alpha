"""
src/nodes/router.py
────────────────────
Router node — the graph's first stop.

Handles ANY geographic entity:
  cities    → "Paris", "Mumbai", "New York"
  countries → "India", "Japan", "France"
  states    → "Maharashtra", "Rajasthan", "California"
  regions   → "Ladakh", "Coorg", "Tuscany"
  districts → "Wayanad", "Leh"
  landmarks → "Taj Mahal area", "Swiss Alps"

Returns a *partial* state update: {city, location_type, route, is_followup}.
"""
from __future__ import annotations

import re
import time

from src.llm import ROUTER_PROMPT, get_llm
from src.schemas import RouterDecision
from src.utils.logging import get_logger
from src.vectorstore.client import SIMILARITY_THRESHOLD, vector_retrieve

log = get_logger(__name__)


def router_node(state: dict) -> dict:
    """
    Extract location + intent, then decide the routing path.

    Routes:
      "vector"       → known location in ChromaDB (Paris / Tokyo / NYC)
      "web"          → unknown location, use DuckDuckGo + LLM fallback
      "weather_only" → follow-up weather question on the same location
    """
    t0         = time.monotonic()
    thread_id  = state.get("thread_id", "?")
    user_query = state.get("user_query", "")
    prev_city  = state.get("city") or "none"

    log.info("router.start", thread_id=thread_id, query=user_query[:80])

    # ── Step 1: LLM-based location extraction ────────────────────────────────
    decision = _extract_with_llm(user_query, prev_city, thread_id)

    location      = decision.city.strip()
    intent        = decision.intent
    location_type = decision.location_type

    # ── Step 2: Follow-up detection ───────────────────────────────────────────
    is_followup = (
        prev_city.lower() == location.lower()
        and intent in ("weather_question", "image_question")
    )

    if is_followup and intent == "weather_question":
        route = "weather_only"
        log.info("router.end", thread_id=thread_id, city=location,
                 location_type=location_type, route=route,
                 duration_ms=int((time.monotonic() - t0) * 1000))
        return {"city": location, "location_type": location_type,
                "route": route, "is_followup": True}

    # ── Step 3: Vector-store similarity check ─────────────────────────────────
    # Countries/states/regions are never in the vector store, so skip the
    # similarity search and go straight to web — avoids a ChromaDB round-trip.
    if location_type in ("country", "state", "region", "district", "landmark"):
        route = "web"
        log.info("router.end", thread_id=thread_id, city=location,
                 location_type=location_type, route=route,
                 reason="non-city location, skip vector",
                 duration_ms=int((time.monotonic() - t0) * 1000))
    else:
        result    = vector_retrieve(location, k=1)
        top_score = result.top_score
        route     = "vector" if top_score >= SIMILARITY_THRESHOLD else "web"
        log.info("router.end", thread_id=thread_id, city=location,
                 location_type=location_type, top_score=round(top_score, 3),
                 route=route, duration_ms=int((time.monotonic() - t0) * 1000))

    return {
        "city":          location,
        "location_type": location_type,
        "route":         route,
        "is_followup":   False,
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_with_llm(query: str, prev_city: str, thread_id: str) -> RouterDecision:
    """Call the LLM to extract location and intent; rule-based fallback on error."""
    prompt = ROUTER_PROMPT.format(query=query, prev_city=prev_city)
    try:
        llm      = get_llm().with_structured_output(RouterDecision)
        decision = llm.invoke(prompt)
        return decision
    except Exception as exc:
        log.warning("router.llm_failed", thread_id=thread_id,
                    error=str(exc), fallback="rule_based")
        return _rule_based_fallback(query, prev_city)


def _rule_based_fallback(query: str, prev_city: str) -> RouterDecision:
    """
    Heuristic extraction when the LLM call fails.
    Handles city, country, and state names.
    """
    # Known countries → immediately tag as country
    COUNTRIES = {
        "india", "japan", "france", "germany", "italy", "spain", "china",
        "australia", "canada", "brazil", "usa", "uk", "russia", "mexico",
        "thailand", "indonesia", "malaysia", "singapore", "vietnam", "nepal",
        "sri lanka", "bangladesh", "pakistan", "turkey", "egypt", "kenya",
        "south africa", "nigeria", "argentina", "chile", "colombia", "peru",
        "new zealand", "portugal", "netherlands", "belgium", "switzerland",
        "austria", "sweden", "norway", "denmark", "finland", "greece",
        "poland", "czech republic", "hungary", "romania", "ukraine",
    }

    # Known Indian states
    INDIAN_STATES = {
        "maharashtra", "rajasthan", "uttar pradesh", "karnataka", "kerala",
        "tamil nadu", "west bengal", "gujarat", "madhya pradesh", "bihar",
        "andhra pradesh", "telangana", "odisha", "assam", "punjab",
        "haryana", "himachal pradesh", "uttarakhand", "goa", "jammu",
        "kashmir", "ladakh", "sikkim", "tripura", "meghalaya", "nagaland",
        "mizoram", "manipur", "arunachal pradesh", "chhattisgarh",
        "jharkhand", "chandigarh", "delhi",
    }

    q_lower = query.lower()

    # Check for weather intent keywords
    is_weather = any(w in q_lower for w in
                     ["weather", "forecast", "rain", "temperature", "climate", "hot", "cold"])
    intent = "weather_question" if is_weather else "overview"

    # Patterns to extract location name
    patterns = [
        r"about\s+([A-Za-z][a-z]+(?:\s+[A-Z][a-z]+)*)",
        r"in\s+([A-Za-z][a-z]+(?:\s+[A-Z][a-z]+)*)",
        r"visit\s+([A-Za-z][a-z]+(?:\s+[A-Z][a-z]+)*)",
        r"(?:tell me about|info on|guide to|travel to)\s+([A-Za-z][a-z]+(?:\s+[A-Z][a-z]+)*)",
    ]

    for pattern in patterns:
        m = re.search(pattern, query, re.IGNORECASE)
        if m:
            name = m.group(1).strip().title()
            loc_type = _infer_location_type(name.lower(), COUNTRIES, INDIAN_STATES)
            return RouterDecision(city=name, location_type=loc_type, intent=intent)

    # If no pattern matches, but query is short (e.g. 1-3 words), assume it's the location itself
    words = query.strip().split()
    if len(words) <= 3 and len(words) > 0:
        name = query.strip().title()
        loc_type = _infer_location_type(name.lower(), COUNTRIES, INDIAN_STATES)
        return RouterDecision(city=name, location_type=loc_type, intent=intent)

    # Fall back to previous location
    name = prev_city if prev_city != "none" else "Unknown"
    loc_type = _infer_location_type(name.lower(), COUNTRIES, INDIAN_STATES)
    return RouterDecision(city=name, location_type=loc_type, intent=intent)


def _infer_location_type(name_lower: str, countries: set, states: set) -> str:
    if name_lower in countries:
        return "country"
    if name_lower in states:
        return "state"
    return "city"
