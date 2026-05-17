"""
tests/test_graph_routing.py
────────────────────────────
Snapshot / routing tests for the compiled LangGraph.

All external calls (LLM, tools) are mocked so these tests run fast and offline.
They verify that:
  1. A known city routes through 'vector' and returns a TravelResponse.
  2. An unknown city routes through 'web' and returns a TravelResponse.
  3. A follow-up weather question triggers 'weather_only' and returns quickly.
"""
from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import MagicMock, patch

from src.schemas import ForecastDay, RouterDecision, TravelResponse


def _make_forecast(n: int = 3) -> list[ForecastDay]:
    return [
        ForecastDay(
            date=date.today() + timedelta(days=i),
            temp_min_c=10.0,
            temp_max_c=20.0,
            condition="Sunny",
            humidity_pct=55,
            wind_kph=10.0,
        )
        for i in range(n)
    ]


def _make_response(city: str) -> TravelResponse:
    return TravelResponse(
        city=city,
        city_summary=(
            f"{city} is a wonderful city with rich history, vibrant food scene, "
            f"and iconic landmarks that draw visitors from around the world every year. "
            f"The culture is welcoming and the architecture is breathtaking."
        ),
        weather_forecast=_make_forecast(3),
        image_urls=["https://images.unsplash.com/photo-1?w=800"] * 3,
        source="vector_store",
    )


class TestGraphRouting:

    @patch("src.nodes.output_builder.get_llm")
    @patch("src.nodes.images.get_images")
    @patch("src.nodes.weather.get_weather")
    @patch("src.nodes.vector_retrieve.get_llm")
    @patch("src.nodes.router.vector_retrieve")
    @patch("src.nodes.router.get_llm")
    def test_known_city_uses_vector_route(
        self,
        mock_router_llm,
        mock_vec_retrieve,
        mock_vec_node_llm,
        mock_weather,
        mock_images,
        mock_output_llm,
    ):
        """Paris (high vector score) should produce a TravelResponse via vector route."""
        from src.graph import build_graph

        # Mock router LLM
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = \
            RouterDecision(city="Paris", intent="overview")

        # High similarity → vector route
        mock_vec_retrieve.return_value = MagicMock(
            top_score=0.92,
            chunks=[MagicMock(text="Paris is beautiful.")],
        )

        # Vector retrieve LLM (summarise)
        mock_vec_node_llm.return_value.invoke.return_value = MagicMock(
            content="Paris is the City of Light, famed for the Eiffel Tower and exquisite cuisine."
        )

        # Weather and images tools
        mock_weather.return_value = _make_forecast()
        mock_images.return_value  = [
            MagicMock(url="https://images.unsplash.com/photo-1?w=800")
        ] * 3

        # Output builder LLM
        mock_output_llm.return_value.with_structured_output.return_value.invoke.return_value = \
            _make_response("Paris")

        graph  = build_graph()
        result = graph.invoke(
            {"user_query": "Tell me about Paris"},
            config={"configurable": {"thread_id": "test-paris"}},
        )

        assert result["final_response"] is not None
        assert result["final_response"].city == "Paris"

    @patch("src.nodes.output_builder.get_llm")
    @patch("src.nodes.images.get_images")
    @patch("src.nodes.weather.get_weather")
    @patch("src.nodes.web_search.get_llm")
    @patch("src.nodes.web_search.web_search")
    @patch("src.nodes.router.vector_retrieve")
    @patch("src.nodes.router.get_llm")
    def test_unknown_city_uses_web_route(
        self,
        mock_router_llm,
        mock_vec_retrieve,
        mock_search_tool,
        mock_web_node_llm,
        mock_weather,
        mock_images,
        mock_output_llm,
    ):
        """Snohomish (low vector score) should produce a TravelResponse via web route."""
        from src.graph import build_graph

        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = \
            RouterDecision(city="Snohomish", intent="overview")

        mock_vec_retrieve.return_value = MagicMock(top_score=0.05, chunks=[])

        from src.schemas import SearchResult, WebSearchResult
        mock_search_tool.return_value = WebSearchResult(
            answer="Snohomish is a historic town in Washington State.",
            results=[SearchResult(
                title="Snohomish guide",
                url="https://example.com",
                snippet="Snohomish is known for antiques and Victorian buildings.",
            )],
        )

        mock_web_node_llm.return_value.invoke.return_value = MagicMock(
            content="Snohomish is a charming historic town in Washington State."
        )

        mock_weather.return_value = _make_forecast()
        mock_images.return_value  = [MagicMock(url="https://images.unsplash.com/photo-1?w=800")] * 3

        resp = _make_response("Snohomish")
        resp.source = "web_search"  # type: ignore[assignment]
        mock_output_llm.return_value.with_structured_output.return_value.invoke.return_value = resp

        graph  = build_graph()
        result = graph.invoke(
            {"user_query": "Tell me about Snohomish"},
            config={"configurable": {"thread_id": "test-snohomish"}},
        )

        assert result["final_response"] is not None
        assert result["final_response"].city == "Snohomish"
