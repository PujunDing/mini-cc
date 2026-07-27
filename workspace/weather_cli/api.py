"""API module: fetch weather, air quality, and sun data."""

import os
import urllib.request
import json
from typing import Any, Dict


API_BASE = "https://wttr.in"
AQICN_BASE = "https://api.waqi.info"
SUN_BASE = "https://api.sunrise-sunset.org"


def _fetch_json(url: str) -> Dict[str, Any]:
    """Fetch JSON from a URL and return parsed dict."""
    req = urllib.request.Request(url, headers={"User-Agent": "weather-cli/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw)


# ── wttr.in ────────────────────────────────────────────────────────

def get_weather(city: str) -> Dict[str, Any]:
    """Fetch full weather data for a city (current + 3-day forecast).

    Returns the raw JSON dict from wttr.in.
    """
    url = f"{API_BASE}/{city}?format=j1"
    return _fetch_json(url)


def get_current(city: str) -> Dict[str, Any]:
    """Fetch only current conditions for a city."""
    data = get_weather(city)
    return data.get("current_condition", [{}])[0]


def get_forecast(city: str) -> list:
    """Fetch the 3-day forecast for a city."""
    data = get_weather(city)
    return data.get("weather", [])


# ── aqicn.org ──────────────────────────────────────────────────────

def _get_aqicn_token() -> str:
    """Get the aqicn.org API token from environment."""
    token = os.environ.get("AQICN_TOKEN", "")
    if not token:
        raise RuntimeError(
            "AQICN_TOKEN environment variable is not set.\n"
            "Get a free token at: https://aqicn.org/data-platform/token/"
        )
    return token


def get_air_quality(city: str) -> Dict[str, Any]:
    """Fetch air quality data for a city from aqicn.org.

    Returns the 'data' field from the API response.
    """
    token = _get_aqicn_token()
    url = f"{AQICN_BASE}/feed/{city}/?token={token}"
    resp = _fetch_json(url)
    if resp.get("status") != "ok":
        raise RuntimeError(f"AQICN API error: {resp.get('data', 'unknown error')}")
    return resp["data"]


# ── sunrise-sunset.org ─────────────────────────────────────────────

def get_sun_times(lat: float, lng: float, date: str = "today") -> Dict[str, Any]:
    """Fetch sunrise/sunset times for given coordinates.

    Args:
        lat: Latitude (-90 to 90)
        lng: Longitude (-180 to 180)
        date: Date string (YYYY-MM-DD) or 'today'. Defaults to 'today'.

    Returns the 'results' field from the API response.
    """
    url = f"{SUN_BASE}/json?lat={lat}&lng={lng}&date={date}&formatted=0"
    resp = _fetch_json(url)
    if resp.get("status") != "OK":
        raise RuntimeError(f"Sunrise-sunset API error: {resp.get('status')}")
    return resp["results"]


def geocode_city(city: str) -> Dict[str, Any]:
    """Get lat/lng for a city using wttr.in (returns city info including coords)."""
    data = get_weather(city)
    # wttr.in response includes nearest_area with latitude/longitude
    nearest = data.get("nearest_area", [{}])
    if nearest:
        area = nearest[0]
        return {
            "lat": float(area.get("latitude", 0)),
            "lng": float(area.get("longitude", 0)),
            "city": area.get("areaName", [{"value": city}])[0].get("value", city),
            "country": area.get("country", [{"value": ""}])[0].get("value", ""),
        }
    return {"lat": 0.0, "lng": 0.0, "city": city, "country": ""}
