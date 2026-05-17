"""
tests/test_tools.py
────────────────────
Unit tests for all tool implementations (mock mode — no real HTTP calls).
"""
from __future__ import annotations

# Mock mode is set in conftest.py
from src.schemas import ForecastDay, TravelImage
from src.tools.image_tool import get_images
from src.tools.mock_tools import mock_images, mock_search, mock_weather
from src.tools.search_tool import _mock_result, web_search
from src.tools.weather_tool import get_weather

# ── Weather tool ──────────────────────────────────────────────────────────────

class TestWeatherTool:

    def test_mock_forecast_returns_correct_count(self):
        forecast = get_weather("Paris", days=7)
        assert len(forecast) == 7

    def test_mock_forecast_is_forecast_day_instances(self):
        forecast = get_weather("Tokyo", days=3)
        assert all(isinstance(d, ForecastDay) for d in forecast)

    def test_mock_forecast_dates_are_sequential(self):
        forecast = get_weather("London", days=5)
        for i in range(1, len(forecast)):
            delta = (forecast[i].date - forecast[i - 1].date).days
            assert delta == 1

    def test_mock_forecast_temperature_validity(self):
        forecast = get_weather("Paris", days=7)
        for day in forecast:
            assert day.temp_max_c >= day.temp_min_c
            assert 0 <= day.humidity_pct <= 100
            assert day.wind_kph >= 0

    def test_mock_forecast_deterministic(self):
        """Same city → same forecast on repeated calls."""
        f1 = get_weather("Paris", days=7)
        f2 = get_weather("Paris", days=7)
        assert [d.condition for d in f1] == [d.condition for d in f2]

    def test_different_cities_give_different_data(self):
        paris = get_weather("Paris", days=3)
        tokyo = get_weather("Tokyo", days=3)
        # At least one day should differ (extremely unlikely they're identical)
        conditions_differ = any(
            p.condition != t.condition for p, t in zip(paris, tokyo, strict=False)
        )
        assert conditions_differ


# ── Image tool ────────────────────────────────────────────────────────────────

class TestImageTool:

    def test_fallback_returns_correct_count(self):
        images = get_images("Paris", count=6)
        assert len(images) == 6

    def test_fallback_returns_travel_image_instances(self):
        images = get_images("Tokyo", count=3)
        assert all(isinstance(img, TravelImage) for img in images)

    def test_fallback_urls_are_strings(self):
        images = get_images("NYC", count=4)
        for img in images:
            url = str(img.url)
            assert url.startswith("http")

    def test_count_capped_at_available(self):
        # Request more than the fallback pool — should still work
        images = get_images("Paris", count=20)
        assert len(images) <= 8   # fallback pool has 8


# ── Search tool ───────────────────────────────────────────────────────────────

class TestSearchTool:

    def test_mock_returns_web_search_result(self):
        result = web_search("Travel guide to Kyoto — culture, food, must-see")
        assert result.answer is not None
        assert len(result.answer) > 20

    def test_mock_results_list_populated(self):
        result = web_search("Travel guide to London")
        assert len(result.results) >= 1

    def test_mock_result_helper(self):
        result = _mock_result("Travel guide to Berlin — culture, food, must-see")
        assert result.answer
        assert result.results


# ── Mock tools helpers ────────────────────────────────────────────────────────

class TestMockTools:

    def test_mock_weather_determinism(self):
        w1 = mock_weather("Sydney", days=5)
        w2 = mock_weather("Sydney", days=5)
        assert [d.date for d in w1] == [d.date for d in w2]

    def test_mock_images_count(self):
        imgs = mock_images("Rome", count=4)
        assert len(imgs) == 4

    def test_mock_search_has_answer(self):
        result = mock_search("Berlin")
        assert result.answer
        assert "Berlin" in result.answer or len(result.answer) > 30
