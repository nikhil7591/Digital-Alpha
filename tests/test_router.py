"""
tests/test_router.py
─────────────────────
Unit tests for router logic and rule-based fallback.
These tests mock the LLM and ChromaDB so they run without any API keys.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from src.nodes.router import _rule_based_fallback, router_node
from src.schemas import RouterDecision


class TestRuleBasedFallback:
    """Test the regex-based city extractor used when the LLM fails."""

    def test_extracts_city_from_about_phrase(self):
        decision = _rule_based_fallback("Tell me about Paris", "none")
        assert decision.city == "Paris"

    def test_extracts_city_from_visit_phrase(self):
        decision = _rule_based_fallback("I want to visit Tokyo", "none")
        assert decision.city == "Tokyo"

    def test_weather_intent_detected(self):
        decision = _rule_based_fallback("What's the weather in London?", "none")
        assert decision.intent == "weather_question"

    def test_overview_intent_default(self):
        decision = _rule_based_fallback("Tell me about Rome", "none")
        assert decision.intent == "overview"

    def test_falls_back_to_prev_city(self):
        # "next week" has no city → should fall back to prev_city
        decision = _rule_based_fallback("what about next week?", "Tokyo")
        assert decision.city == "Tokyo"

    def test_router_decision_is_pydantic_model(self):
        result = _rule_based_fallback("Tell me about Berlin", "none")
        assert isinstance(result, RouterDecision)


class TestRouterNodeMocked:
    """Router node tests with both LLM and vector store mocked out."""

    @patch("src.nodes.router.vector_retrieve")
    @patch("src.nodes.router.get_llm")
    def test_routes_to_vector_when_high_score(self, mock_get_llm, mock_vector):
        """A high similarity score should route to 'vector'."""
        # Arrange
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value.invoke.return_value = RouterDecision(
            city="Paris", intent="overview"
        )
        mock_get_llm.return_value = mock_llm

        mock_result = MagicMock()
        mock_result.top_score = 0.92
        mock_vector.return_value = mock_result

        state = {"user_query": "Tell me about Paris", "thread_id": "t1"}

        # Act
        update = router_node(state)

        # Assert
        assert update["route"] == "vector"
        assert update["city"] == "Paris"
        assert update["is_followup"] is False

    @patch("src.nodes.router.vector_retrieve")
    @patch("src.nodes.router.get_llm")
    def test_routes_to_web_when_low_score(self, mock_get_llm, mock_vector):
        """A low similarity score should route to 'web'."""
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value.invoke.return_value = RouterDecision(
            city="Snohomish", intent="overview"
        )
        mock_get_llm.return_value = mock_llm

        mock_result = MagicMock()
        mock_result.top_score = 0.12
        mock_vector.return_value = mock_result

        state = {"user_query": "Tell me about Snohomish", "thread_id": "t2"}
        update = router_node(state)

        assert update["route"] == "web"
        assert update["city"] == "Snohomish"

    @patch("src.nodes.router.vector_retrieve")
    @patch("src.nodes.router.get_llm")
    def test_detects_followup_weather_question(self, mock_get_llm, mock_vector):
        """Same city + weather intent → weather_only route."""
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value.invoke.return_value = RouterDecision(
            city="Tokyo", intent="weather_question"
        )
        mock_get_llm.return_value = mock_llm
        mock_vector.return_value = MagicMock(top_score=0.9)

        state = {
            "user_query": "what about next week?",
            "thread_id":  "t3",
            "city":       "Tokyo",   # previous city in memory
        }
        update = router_node(state)

        assert update["route"] == "weather_only"
        assert update["is_followup"] is True
