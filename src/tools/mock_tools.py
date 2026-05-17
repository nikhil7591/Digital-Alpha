"""
src/tools/mock_tools.py
───────────────────────
Centralised mock data used when USE_MOCKS=true.

All mocks are deterministic so tests and demos always produce the same output.
"""
from __future__ import annotations

import random
from datetime import date, timedelta

from src.schemas import ForecastDay, SearchResult, TravelImage, WebSearchResult


def mock_weather(city: str, days: int = 7) -> list[ForecastDay]:
    rng = random.Random(hash(city.lower()))
    conditions = [
        "Clear sky", "Partly cloudy", "Overcast",
        "Light rain", "Sunny", "Moderate rain", "Light snow",
    ]
    base_min = rng.uniform(5, 22)
    base_max = base_min + rng.uniform(4, 14)
    return [
        ForecastDay(
            date=date.today() + timedelta(days=i),
            temp_min_c=round(base_min + rng.uniform(-3, 3), 1),
            temp_max_c=round(base_max + rng.uniform(-3, 3), 1),
            condition=rng.choice(conditions),
            humidity_pct=rng.randint(40, 90),
            wind_kph=round(rng.uniform(4, 35), 1),
        )
        for i in range(days)
    ]


def mock_images(city: str, count: int = 6) -> list[TravelImage]:
    urls = [
        "https://images.unsplash.com/photo-1499856871958-5b9627545d1a?w=800",
        "https://images.unsplash.com/photo-1540959733332-eab4deabeeaf?w=800",
        "https://images.unsplash.com/photo-1534430480872-3498386e7856?w=800",
        "https://images.unsplash.com/photo-1563492065599-3520f775eeed?w=800",
        "https://images.unsplash.com/photo-1467269204594-9661b134dd2b?w=800",
        "https://images.unsplash.com/photo-1516912481808-3406841bd33c?w=800",
        "https://images.unsplash.com/photo-1558618666-fcd25c85cd64?w=800",
        "https://images.unsplash.com/photo-1552832230-c0197dd311b5?w=800",
    ]
    rng = random.Random(hash(city.lower()))
    rng.shuffle(urls)
    return [
        TravelImage(
            url=url,
            photographer="Mock Photographer",
            alt_text=f"Travel photo of {city}",
        )
        for url in urls[:count]
    ]


def mock_search(city: str) -> WebSearchResult:
    return WebSearchResult(
        answer=(
            f"{city} is a captivating city celebrated for its rich history, vibrant street "
            f"culture, and outstanding cuisine. From ancient monuments to modern art galleries, "
            f"it offers something for every traveller. The local food scene is a highlight, "
            f"with bustling markets and award-winning restaurants at every turn."
        ),
        results=[
            SearchResult(
                title=f"Complete Travel Guide to {city}",
                url=f"https://example.com/{city.lower()}",
                snippet=f"Everything you need to know before visiting {city}.",
            ),
        ],
    )
