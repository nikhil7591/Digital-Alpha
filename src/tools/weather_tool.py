"""
src/tools/weather_tool.py
─────────────────────────
Weather tool — Open-Meteo backend (completely free, no API key required).

Flow:
  1. Geocode the location name → (latitude, longitude) via Open-Meteo Geocoding API.
     Handles cities, countries, states, and regions.
     For countries: geocodes to the capital / most prominent location.
     For states/regions: geocodes to the most prominent city in that area.
  2. Fetch 7-day daily forecast via Open-Meteo Forecast API.
  3. Map WMO weather codes to human-readable condition strings.
  4. Return list[ForecastDay].

Mock mode (USE_MOCKS=true):
  Returns deterministic fake data with no HTTP calls.
"""
from __future__ import annotations

import os
import random
from datetime import date, timedelta

import httpx

from src.schemas import ForecastDay
from src.utils.logging import get_logger
from src.utils.retry import with_retry

log = get_logger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL  = "https://api.open-meteo.com/v1/forecast"
TIMEOUT       = 10.0

# WMO Weather Interpretation Codes → human-readable strings
WMO_CODES: dict[int, str] = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Foggy", 48: "Icy fog",
    51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
    77: "Snow grains",
    80: "Slight showers", 81: "Moderate showers", 82: "Heavy showers",
    85: "Slight snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm + hail", 99: "Thunderstorm + heavy hail",
}

# Country → capital city mapping (used when country geocoding returns poor results)
COUNTRY_CAPITALS: dict[str, str] = {
    "india":         "New Delhi",
    "japan":         "Tokyo",
    "france":        "Paris",
    "germany":       "Berlin",
    "italy":         "Rome",
    "spain":         "Madrid",
    "china":         "Beijing",
    "australia":     "Canberra",
    "canada":        "Ottawa",
    "brazil":        "Brasília",
    "usa":           "Washington DC",
    "uk":            "London",
    "russia":        "Moscow",
    "mexico":        "Mexico City",
    "thailand":      "Bangkok",
    "indonesia":     "Jakarta",
    "malaysia":      "Kuala Lumpur",
    "singapore":     "Singapore",
    "vietnam":       "Hanoi",
    "nepal":         "Kathmandu",
    "sri lanka":     "Colombo",
    "bangladesh":    "Dhaka",
    "pakistan":      "Islamabad",
    "turkey":        "Ankara",
    "egypt":         "Cairo",
    "kenya":         "Nairobi",
    "south africa":  "Pretoria",
    "nigeria":       "Abuja",
    "argentina":     "Buenos Aires",
    "chile":         "Santiago",
    "colombia":      "Bogotá",
    "peru":          "Lima",
    "new zealand":   "Wellington",
    "portugal":      "Lisbon",
    "netherlands":   "Amsterdam",
    "belgium":       "Brussels",
    "switzerland":   "Bern",
    "austria":       "Vienna",
    "sweden":        "Stockholm",
    "norway":        "Oslo",
    "denmark":       "Copenhagen",
    "finland":       "Helsinki",
    "greece":        "Athens",
    "poland":        "Warsaw",
}

# Indian states → major city mapping
INDIAN_STATE_CITIES: dict[str, str] = {
    "maharashtra":     "Mumbai",
    "rajasthan":       "Jaipur",
    "uttar pradesh":   "Lucknow",
    "karnataka":       "Bengaluru",
    "kerala":          "Thiruvananthapuram",
    "tamil nadu":      "Chennai",
    "west bengal":     "Kolkata",
    "gujarat":         "Ahmedabad",
    "madhya pradesh":  "Bhopal",
    "bihar":           "Patna",
    "andhra pradesh":  "Amaravati",
    "telangana":       "Hyderabad",
    "odisha":          "Bhubaneswar",
    "assam":           "Guwahati",
    "punjab":          "Chandigarh",
    "haryana":         "Chandigarh",
    "himachal pradesh": "Shimla",
    "uttarakhand":     "Dehradun",
    "goa":             "Panaji",
    "jammu":           "Jammu",
    "kashmir":         "Srinagar",
    "ladakh":          "Leh",
    "sikkim":          "Gangtok",
    "chhattisgarh":    "Raipur",
    "jharkhand":       "Ranchi",
    "delhi":           "New Delhi",
}

USE_MOCKS = os.getenv("USE_MOCKS", "false").lower() == "true"


# ── Public API ────────────────────────────────────────────────────────────────

def get_weather(city: str, days: int = 7) -> list[ForecastDay]:
    """
    Return a list of ForecastDay objects for any geographic location.

    Handles cities, countries, states, regions, and districts.
    For countries, geocodes to the capital city.
    For Indian states, geocodes to the state's major city.
    """
    if USE_MOCKS:
        return _mock_forecast(city, days)

    try:
        lat, lon, resolved = _geocode_with_fallback(city)
        log.info("weather.geocoded", location=city, resolved=resolved, lat=lat, lon=lon)
        forecast = _fetch_forecast(lat, lon, days)
        log.info("weather.fetched", location=city, days=len(forecast))
        return forecast
    except Exception as exc:
        log.error("weather.error", location=city, error=str(exc))
        raise RuntimeError(f"Weather fetch failed for '{city}': {exc}") from exc


# ── Geocoding with multi-step fallback ────────────────────────────────────────

def _geocode_with_fallback(location: str) -> tuple[float, float, str]:
    """
    Geocode any location with a multi-step fallback chain:
      1. Try geocoding the name directly
      2. If it's a known country → try the capital city
      3. If it's a known Indian state → try the state's major city
      4. Append ", India" and retry (helps with Indian cities/towns)
      5. Raise if all attempts fail
    """
    loc_lower = location.lower().strip()

    # Step 1: direct geocoding
    try:
        return _geocode(location)
    except ValueError:
        pass

    # Step 2: country → capital
    if loc_lower in COUNTRY_CAPITALS:
        capital = COUNTRY_CAPITALS[loc_lower]
        log.info("weather.geocode_fallback", original=location, trying=capital, reason="country_capital")
        return _geocode(capital)

    # Step 3: Indian state → major city
    if loc_lower in INDIAN_STATE_CITIES:
        city = INDIAN_STATE_CITIES[loc_lower]
        log.info("weather.geocode_fallback", original=location, trying=city, reason="state_capital")
        return _geocode(city)

    # Step 4: Try appending ", India" for Indian place names
    india_query = f"{location}, India"
    try:
        log.info("weather.geocode_fallback", original=location, trying=india_query, reason="india_append")
        return _geocode(india_query)
    except ValueError:
        pass

    # Step 5: Give up
    raise ValueError(
        f"Could not geocode '{location}'. "
        "Try a more specific name (e.g. city name or state capital)."
    )


@with_retry(max_attempts=2, wait_seconds=1.0)
def _geocode(query: str) -> tuple[float, float, str]:
    """Direct geocoding call. Raises ValueError if no result found."""
    with httpx.Client(timeout=TIMEOUT) as client:
        r = client.get(GEOCODING_URL, params={
            "name": query, "count": 3, "language": "en",
        })
        r.raise_for_status()
        data = r.json()

    results = data.get("results")
    if not results:
        raise ValueError(f"No geocoding result for '{query}'")

    top = results[0]
    name = top.get("name", query)
    country = top.get("country", "")
    admin1  = top.get("admin1", "")

    # Build a descriptive display name
    parts = [p for p in [name, admin1, country] if p and p != name]
    display = f"{name}, {', '.join(parts)}" if parts else name

    return float(top["latitude"]), float(top["longitude"]), display


@with_retry(max_attempts=2, wait_seconds=1.0)
def _fetch_forecast(lat: float, lon: float, days: int) -> list[ForecastDay]:
    """Call Open-Meteo forecast endpoint and parse into ForecastDay list."""
    params = {
        "latitude":   lat,
        "longitude":  lon,
        "daily": ",".join([
            "temperature_2m_max", "temperature_2m_min",
            "weathercode", "precipitation_probability_max",
            "windspeed_10m_max", "relative_humidity_2m_max",
        ]),
        "timezone":      "auto",
        "forecast_days": min(days, 7),
    }

    with httpx.Client(timeout=TIMEOUT) as client:
        r = client.get(FORECAST_URL, params=params)
        r.raise_for_status()
        data = r.json()

    daily   = data["daily"]
    results: list[ForecastDay] = []

    for i, day_str in enumerate(daily["time"]):
        wmo_code  = int(daily["weathercode"][i])
        condition = WMO_CODES.get(wmo_code, f"Code {wmo_code}")

        humidity_raw = daily.get("relative_humidity_2m_max", [])
        humidity     = int(humidity_raw[i]) if i < len(humidity_raw) else 60

        results.append(ForecastDay(
            date=date.fromisoformat(day_str),
            temp_min_c=round(float(daily["temperature_2m_min"][i]), 1),
            temp_max_c=round(float(daily["temperature_2m_max"][i]), 1),
            condition=condition,
            humidity_pct=max(0, min(100, humidity)),
            wind_kph=round(float(daily["windspeed_10m_max"][i]), 1),
        ))

    return results


def _mock_forecast(location: str, days: int) -> list[ForecastDay]:
    """Deterministic mock forecast keyed by location hash."""
    rng  = random.Random(hash(location.lower()))
    cond = ["Clear sky", "Partly cloudy", "Overcast", "Light rain",
            "Sunny", "Moderate rain", "Thunderstorm"]
    base_min = rng.uniform(8, 28)
    base_max = base_min + rng.uniform(4, 12)

    return [
        ForecastDay(
            date=date.today() + timedelta(days=i),
            temp_min_c=round(base_min + rng.uniform(-3, 3), 1),
            temp_max_c=round(base_max + rng.uniform(-3, 3), 1),
            condition=rng.choice(cond),
            humidity_pct=rng.randint(40, 90),
            wind_kph=round(rng.uniform(4, 35), 1),
        )
        for i in range(days)
    ]
