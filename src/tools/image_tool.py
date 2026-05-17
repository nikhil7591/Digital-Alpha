"""
src/tools/image_tool.py
───────────────────────
Image tool — Pexels API backend (free, 200 req/hr on the free plan).

If PEXELS_API_KEY is not set (or USE_MOCKS=true), falls back to a curated
set of hard-coded Unsplash CDN URLs that require zero sign-up.

Pexels docs: https://www.pexels.com/api/documentation/
"""
from __future__ import annotations

import os
import random

import httpx

from src.schemas import TravelImage
from src.utils.logging import get_logger
from src.utils.retry import with_retry

log = get_logger(__name__)

PEXELS_SEARCH_URL = "https://api.pexels.com/v1/search"
TIMEOUT           = 10.0

USE_MOCKS       = os.getenv("USE_MOCKS", "false").lower() == "true"
PEXELS_API_KEY  = os.getenv("PEXELS_API_KEY", "")

# ── Curated fallback URLs (no API key needed) ─────────────────────────────────
# These are stable Unsplash source URLs that return real travel images.
_FALLBACK_URLS: list[str] = [
    "https://images.unsplash.com/photo-1499856871958-5b9627545d1a?w=800",  # Paris
    "https://images.unsplash.com/photo-1540959733332-eab4deabeeaf?w=800",  # Tokyo
    "https://images.unsplash.com/photo-1534430480872-3498386e7856?w=800",  # NYC
    "https://images.unsplash.com/photo-1563492065599-3520f775eeed?w=800",  # city 4
    "https://images.unsplash.com/photo-1467269204594-9661b134dd2b?w=800",  # city 5
    "https://images.unsplash.com/photo-1516912481808-3406841bd33c?w=800",  # city 6
    "https://images.unsplash.com/photo-1558618666-fcd25c85cd64?w=800",     # city 7
    "https://images.unsplash.com/photo-1552832230-c0197dd311b5?w=800",     # Rome
]


# ── Public API ────────────────────────────────────────────────────────────────

def get_images(city: str, count: int = 6) -> list[TravelImage]:
    """
    Return up to `count` TravelImage objects for the given city.

    Priority:
      1. Pexels (if PEXELS_API_KEY is set and USE_MOCKS is false)
      2. Curated fallback URLs (shuffled per city for variety)
    """
    if USE_MOCKS or not PEXELS_API_KEY:
        log.info("images.fallback", city=city, reason="mock or no key")
        return _fallback_images(city, count)

    try:
        images = _fetch_pexels(city, count)
        log.info("images.fetched", city=city, count=len(images))
        return images
    except Exception as exc:
        log.warning("images.pexels_error", city=city, error=str(exc), fallback=True)
        return _fallback_images(city, count)


# ── Internal helpers ──────────────────────────────────────────────────────────

@with_retry(max_attempts=2, wait_seconds=1.0)
def _fetch_pexels(city: str, count: int) -> list[TravelImage]:
    """Query Pexels and return TravelImage list."""
    headers = {"Authorization": PEXELS_API_KEY}
    params  = {
        "query":       f"{city} travel landmark",
        "per_page":    min(count, 15),
        "orientation": "landscape",
        "size":        "medium",
    }

    with httpx.Client(timeout=TIMEOUT) as client:
        r = client.get(PEXELS_SEARCH_URL, headers=headers, params=params)
        r.raise_for_status()
        data = r.json()

    photos = data.get("photos", [])
    images: list[TravelImage] = []

    for photo in photos[:count]:
        url = photo.get("src", {}).get("large2x") or photo.get("src", {}).get("large", "")
        if not url:
            continue
        images.append(TravelImage(
            url=url,
            photographer=photo.get("photographer"),
            alt_text=photo.get("alt") or f"Travel photo of {city}",
        ))

    if not images:
        raise ValueError("Pexels returned zero photos")

    return images


def _fallback_images(city: str, count: int) -> list[TravelImage]:
    """Return shuffled curated fallback images (deterministic per city)."""
    rng   = random.Random(hash(city.lower()))
    urls  = _FALLBACK_URLS[:]
    rng.shuffle(urls)
    return [
        TravelImage(
            url=url,
            photographer="Various photographers (Unsplash)",
            alt_text=f"Travel photo of {city}",
        )
        for url in urls[:count]
    ]
