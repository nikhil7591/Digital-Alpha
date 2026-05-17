"""
src/tools/registry.py
─────────────────────
Central tool registry used by:
  • tool_executor_node  — dispatches LLM tool_calls to real Python functions
  • output_builder_node — binds tools to the LLM via .bind_tools()

Every entry must be a *synchronous, JSON-serialisable* callable.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from src.tools.image_tool import get_images
from src.tools.search_tool import web_search
from src.tools.weather_tool import get_weather
from src.vectorstore.client import vector_retrieve

# ── Dispatch map ─────────────────────────────────────────────────────────────

TOOL_REGISTRY: dict[str, Callable[..., Any]] = {
    "get_weather":     get_weather,
    "get_images":      get_images,
    "web_search":      web_search,
    "vector_retrieve": vector_retrieve,
}


# ── OpenAI-style tool specs (given to LLM via .bind_tools()) ─────────────────

TOOL_SPECS: list[dict] = [
    {
        "name": "get_weather",
        "description": (
            "Fetch a 7-day daily weather forecast for a city. "
            "Returns min/max temperature (°C), weather condition, humidity, and wind speed."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "City name, e.g. 'Tokyo' or 'New York'",
                },
                "days": {
                    "type": "integer",
                    "description": "Number of forecast days (1–7)",
                    "minimum": 1,
                    "maximum": 7,
                    "default": 7,
                },
            },
            "required": ["city"],
        },
    },
    {
        "name": "get_images",
        "description": (
            "Fetch travel photos for a city. "
            "Returns a list of image URLs with photographer credits."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "City name"},
                "count": {
                    "type": "integer",
                    "description": "Number of images to return (1–8)",
                    "minimum": 1,
                    "maximum": 8,
                    "default": 6,
                },
            },
            "required": ["city"],
        },
    },
    {
        "name": "web_search",
        "description": (
            "Search the web for travel information about a city. "
            "Returns a condensed answer and a list of source snippets."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query, e.g. 'Travel guide to Kyoto — culture, food, must-see'",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of results",
                    "default": 5,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "vector_retrieve",
        "description": (
            "Retrieve travel facts about a city from the local knowledge base. "
            "Returns similarity score and text chunks."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string"},
                "k": {
                    "type": "integer",
                    "description": "Number of chunks to retrieve",
                    "default": 3,
                },
            },
            "required": ["city"],
        },
    },
]
