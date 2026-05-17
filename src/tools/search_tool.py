"""
src/tools/search_tool.py
────────────────────────
Web search tool — DuckDuckGo backend (no API key required).

DuckDuckGo returns a list of {title, href, body} dicts. Because there is no
pre-built "answer" field (unlike Tavily), we pass the raw snippets through a
lightweight LLM call to produce a condensed summary paragraph.

This is intentionally kept synchronous — the async complexity is not worth it
for a single search call, and it makes the tool easier to test.
"""
from __future__ import annotations

import os

from src.schemas import SearchResult, WebSearchResult
from src.utils.logging import get_logger

log = get_logger(__name__)

USE_MOCKS = os.getenv("USE_MOCKS", "false").lower() == "true"


# ── Public API ────────────────────────────────────────────────────────────────

def web_search(query: str, max_results: int = 5) -> WebSearchResult:
    """
    Search DuckDuckGo for `query` and return a WebSearchResult.

    The `answer` field is populated by passing the top snippets through
    the LLM (TOOL_CONDENSE_PROMPT). Falls back gracefully on any error.
    """
    if USE_MOCKS:
        return _mock_result(query)

    try:
        raw_results = _ddg_search(query, max_results)
        log.info("search.fetched", query=query, results=len(raw_results))

        answer = _condense_with_llm(query, raw_results)
        return WebSearchResult(answer=answer, results=raw_results)

    except Exception as exc:
        log.error("search.error", query=query, error=str(exc))
        return WebSearchResult(answer=None, results=[])


# ── Internal helpers ──────────────────────────────────────────────────────────

def _ddg_search(query: str, max_results: int) -> list[SearchResult]:
    """Call DuckDuckGo and return structured results."""
    try:
        from duckduckgo_search import DDGS
    except ImportError as exc:
        raise ImportError(
            "duckduckgo-search is not installed. Run: pip install duckduckgo-search"
        ) from exc

    raw: list[dict] = []
    with DDGS() as ddgs:
        raw = list(ddgs.text(query, max_results=max_results))

    return [
        SearchResult(
            title=r.get("title", ""),
            url=r.get("href", ""),
            snippet=r.get("body", ""),
        )
        for r in raw
        if r.get("body")  # skip results with no content
    ]


def _condense_with_llm(query: str, results: list[SearchResult]) -> str | None:
    """Use the LLM to condense raw search snippets into one readable paragraph."""
    if not results:
        return None

    from src.llm import TOOL_CONDENSE_PROMPT, get_llm

    context = "\n\n".join(
        f"[{i+1}] {r.title}\n{r.snippet}" for i, r in enumerate(results)
    )
    prompt = TOOL_CONDENSE_PROMPT.format(query=query, results=context)

    try:
        llm      = get_llm()
        response = llm.invoke(prompt)
        return response.content.strip()
    except Exception as exc:
        log.warning("search.condense_failed", error=str(exc))
        # Graceful fallback — return the best raw snippet
        return results[0].snippet if results else None


def _mock_result(query: str) -> WebSearchResult:
    """Deterministic mock for testing."""
    city = query.split("Travel guide to")[-1].strip().split(" —")[0].strip() or "the city"
    return WebSearchResult(
        answer=(
            f"{city} is a fascinating destination known for its rich cultural heritage, "
            f"vibrant culinary scene, and iconic landmarks. Visitors flock to its historic "
            f"neighbourhoods, world-class museums, and lively markets throughout the year."
        ),
        results=[
            SearchResult(
                title=f"Travel guide to {city}",
                url=f"https://example.com/travel/{city.lower().replace(' ', '-')}",
                snippet=f"Explore the best of {city} — from street food to ancient ruins.",
            )
        ],
    )
