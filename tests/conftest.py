"""
tests/conftest.py
──────────────────
Pytest fixtures shared across all test modules.
All tests run in MOCK mode so no real API calls are made.
"""
from __future__ import annotations

import os

import pytest

# Force mock mode for the entire test suite
os.environ["USE_MOCKS"]      = "true"
os.environ["LLM_PROVIDER"]   = "groq"
os.environ["GROQ_API_KEY"]   = "test-key-not-used-in-mocks"
os.environ["VECTOR_DIR"]     = "/tmp/test_chroma"
os.environ["LOG_LEVEL"]      = "WARNING"


@pytest.fixture(scope="session")
def sample_state() -> dict:
    """A minimal AgentState for testing nodes."""
    return {
        "user_query":      "Tell me about Paris",
        "thread_id":       "test-thread-001",
        "city":            "Paris",
        "route":           "vector",
        "is_followup":     False,
        "retrieved_chunks": [],
        "web_results":     [],
        "city_summary":    None,
        "weather_forecast": None,
        "image_urls":      None,
        "messages":        [],
        "final_response":  None,
        "errors":          [],
    }


@pytest.fixture(scope="session")
def paris_summary() -> str:
    return (
        "Paris, the City of Light, is the capital of France and one of the world's most "
        "visited destinations. Its iconic Eiffel Tower, world-class cuisine, and magnificent "
        "art collections in the Louvre make it a timeless city for explorers and romantics alike. "
        "The city's boulevards, café culture, and historic neighbourhoods like Montmartre and "
        "the Marais offer endless discovery across its 20 arrondissements."
    )
