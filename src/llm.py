"""
src/llm.py
──────────
LLM client factory and all prompt templates.

Provider priority: Groq (free, fast) → OpenAI → Anthropic.
The factory is @lru_cache so the same client instance is reused across the
entire lifetime of the Streamlit session.

Location handling
─────────────────
All prompts use the generic term "location" so they work equally well for
cities, countries, states, regions, districts, and landmarks.
"""
from __future__ import annotations

import os
from functools import lru_cache

from langchain_core.language_models.chat_models import BaseChatModel

# ─────────────────────────────────────────────────────────────────────────────
# Factory
# ─────────────────────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def get_llm() -> BaseChatModel:
    """Return a cached LLM client based on LLM_PROVIDER env var."""
    provider = os.getenv("LLM_PROVIDER", "groq").lower()
    model    = os.getenv("LLM_MODEL", "")

    if provider == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(
            model=model or "llama-3.3-70b-versatile",
            temperature=0.2,
            max_retries=2,
        )

    if provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=model or "gpt-4o",
            temperature=0.2,
            max_retries=2,
        )

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=model or "claude-3-5-sonnet-latest",
            temperature=0.2,
            max_retries=2,
        )

    raise ValueError(
        f"Unknown LLM_PROVIDER '{provider}'. Choose: groq | openai | anthropic"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Prompt templates
# ─────────────────────────────────────────────────────────────────────────────

ROUTER_PROMPT = """\
You are a routing assistant. Extract the geographic entity and classify the user's intent.

Rules for "city":
- Extract ANY geographic entity the user is asking about.
- This can be a CITY (Paris, Mumbai, New York), a COUNTRY (India, Japan, France),
  a STATE/PROVINCE (Maharashtra, Rajasthan, California, Uttar Pradesh),
  a REGION (Himalayas, Tuscany, Coorg, Ladakh), a DISTRICT (Wayanad, Coorg),
  or a LANDMARK AREA (Taj Mahal, Swiss Alps, Kerala Backwaters).
- Always return the most specific geographic name the user mentioned.
- Do NOT reduce a country to a city (e.g. "India" stays "India", not "New Delhi").
- If the user says a follow-up like "next week?" or "any photos?", return the
  previous location from the conversation context.

Rules for "location_type":
- "city"      → a specific city or town
- "country"   → a sovereign nation (India, France, Japan …)
- "state"     → a state, province, or territory (Maharashtra, California …)
- "region"    → a geographic/cultural region (Coorg, Ladakh, Tuscany …)
- "district"  → a district or sub-region
- "landmark"  → a specific landmark or its surrounding area
- "other"     → anything else that is geographically meaningful

Rules for "intent":
- "overview"          → general info, travel guide, what to see/do
- "weather_question"  → weather, forecast, temperature, rain, climate
- "image_question"    → photos, pictures, images

Previous location in conversation: {prev_city}
User query: {query}

Respond with valid JSON only — no extra text:
{{"city": "<location name>", "location_type": "<type>", "intent": "<intent>"}}
"""

SUMMARIZE_FROM_CHUNKS_PROMPT = """\
You are an award-winning travel writer with deep knowledge of world geography.
Using ONLY the context passages below, write a vivid, engaging summary of {city}
in 150–250 words. Cover: history & culture, cuisine, and top must-see attractions.
Do NOT invent facts not present in the context.

Context:
{context}

Summary (150–250 words):
"""

SUMMARIZE_FROM_WEB_PROMPT = """\
You are an award-winning travel writer. Using the web search results below,
write a vivid, engaging summary of {city} in 150–250 words.
If {city} is a country or state, cover its most famous regions, culture, cuisine,
and top tourist attractions. If it is a city or town, cover its history, food,
and must-see sights. Synthesise naturally — do NOT list sources or URLs.

Search results:
{context}

Summary (150–250 words):
"""

OUTPUT_BUILDER_PROMPT = """\
Produce a complete TravelResponse JSON object for the location "{city}".

Use EXACTLY the data provided below — do not invent or modify any values.

Location summary (use verbatim):
{summary}

Weather forecast (use verbatim — list of ForecastDay dicts):
{weather}

Image URLs (use verbatim — list of strings):
{images}

Source: {source}
Generated at (UTC ISO-8601): {generated_at}

Return a single valid JSON object matching the TravelResponse schema.
"""

TOOL_CONDENSE_PROMPT = """\
The following are raw web-search results for the query "{query}".
Write a single concise paragraph (80–120 words) that summarises the key facts.
Do NOT mention sources, URLs, or search engines.

Results:
{results}

Summary paragraph:
"""
