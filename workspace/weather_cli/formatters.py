"""Formatters: human-readable and JSON output for weather data."""

import json
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List


def _safe_emoji(emoji: str, fallback: str) -> str:
    """Return emoji if terminal supports it, else ASCII fallback."""
    try:
        emoji.encode(sys.stdout.encoding or "utf-8")
        return emoji
    except (UnicodeEncodeError, AttributeError):
        return fallback


# ── Current weather ────────────────────────────────────────────────

def format_current(data: Dict[str, Any]) -> str:
    """Format current weather data into a human-readable string."""
    desc = data.get("weatherDesc", [{"value": "N/A"}])[0]["value"]
    lines = [
        f"{_safe_emoji('🌍', '[C]')}  Current Weather",
        f"├─ Temperature : {data.get('temp_C', '?')}°C  (feels like {data.get('FeelsLikeC', '?')}°C)",
        f"├─ Condition   : {desc}",
        f"├─ Humidity    : {data.get('humidity', '?')}%",
        f"├─ Wind        : {data.get('windspeedKmph', '?')} km/h  {data.get('winddir16Point', '?')}",
        f"├─ Pressure    : {data.get('pressure', '?')} mb",
        f"├─ Visibility  : {data.get('visibility', '?')} km",
        f"├─ UV Index    : {data.get('uvIndex', '?')}",
        f"└─ Cloud       : {data.get('cloudcover', '?')}%",
    ]
    return "\n".join(lines)


# ── Forecast ───────────────────────────────────────────────────────

def format_forecast_day(day: Dict[str, Any]) -> str:
    """Format a single forecast day into a human-readable string."""
    date = day.get("date", "?")
    desc = "N/A"
    hourly = day.get("hourly", [])
    if hourly:
        midday = hourly[min(len(hourly) - 1, 4)]
        desc = midday.get("weatherDesc", [{"value": "N/A"}])[0]["value"]

    astro = day.get("astronomy", [{}])[0]

    lines = [
        f"{_safe_emoji('📅', '[D]')}  {date}",
        f"├─ Avg Temp    : {day.get('avgtempC', '?')}°C  (min {day.get('mintempC', '?')} / max {day.get('maxtempC', '?')})",
        f"├─ Condition   : {desc}",
        f"├─ Sunrise     : {astro.get('sunrise', '?')}",
        f"├─ Sunset      : {astro.get('sunset', '?')}",
        f"└─ Moon Phase  : {astro.get('moon_phase', '?')}",
    ]
    return "\n".join(lines)


def format_forecast(days: List[Dict[str, Any]]) -> str:
    """Format a 3-day forecast into a human-readable string."""
    header = f"{_safe_emoji('📋', '[F]')}  3-Day Forecast\n{'─' * 35}"
    day_texts = [format_forecast_day(d) for d in days]
    return "\n\n".join([header] + day_texts)


# ── Air Quality ────────────────────────────────────────────────────

_AQI_LEVELS = [
    (50, "Good", "🟢"),
    (100, "Moderate", "🟡"),
    (150, "Unhealthy for Sensitive", "🟠"),
    (200, "Unhealthy", "🔴"),
    (300, "Very Unhealthy", "🟣"),
    (float("inf"), "Hazardous", "🟤"),
]


def _aqi_level(aqi: float) -> tuple:
    """Return (label, emoji) for an AQI value."""
    for threshold, label, emoji in _AQI_LEVELS:
        if aqi <= threshold:
            return label, _safe_emoji(emoji, f"[{label[0]}]")
    return "Unknown", "?"


def format_air_quality(data: Dict[str, Any]) -> str:
    """Format air quality data into a human-readable string."""
    aqi = data.get("aqi", "?")
    try:
        aqi_val = float(aqi)
    except (ValueError, TypeError):
        aqi_val = 0
    label, icon = _aqi_level(aqi_val)

    city_info = data.get("city", {})
    city_name = city_info.get("name", "?")

    iaqi = data.get("iaqi", {})

    def _get_pollutant(key: str) -> str:
        val = iaqi.get(key, {}).get("v", "?")
        return str(val)

    lines = [
        f"{_safe_emoji('💨', '[AQ]')}  Air Quality — {city_name}",
        f"├─ AQI         : {aqi}  ({icon} {label})",
        f"├─ PM2.5       : {_get_pollutant('pm25')} ug/m3",
        f"├─ PM10        : {_get_pollutant('pm10')} ug/m3",
        f"├─ Ozone       : {_get_pollutant('o3')} ug/m3",
        f"├─ NO2         : {_get_pollutant('no2')} ug/m3",
        f"├─ SO2         : {_get_pollutant('so2')} ug/m3",
        f"├─ CO          : {_get_pollutant('co')} ug/m3",
        f"└─ Temperature : {_get_pollutant('t')} C",
    ]
    return "\n".join(lines)


# ── Sun times ──────────────────────────────────────────────────────

def _format_utc_time(iso_str: str) -> str:
    """Convert ISO 8601 UTC time to local HH:MM:SS."""
    try:
        dt = datetime.fromisoformat(iso_str)
        local = dt.astimezone()
        return local.strftime("%H:%M:%S")
    except (ValueError, TypeError):
        return iso_str


def _format_duration(seconds: int) -> str:
    """Format seconds as HH:MM:SS."""
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}h {m:02d}m {s:02d}s"


def format_sun_times(results: Dict[str, Any], location: Dict[str, Any]) -> str:
    """Format sunrise/sunset data into a human-readable string."""
    city = location.get("city", "?")
    country = location.get("country", "")

    loc_line = f"{city}"
    if country:
        loc_line += f", {country}"

    lines = [
        f"{_safe_emoji('🌅', '[S]')}  Sun Times — {loc_line}",
        f"├─ Latitude    : {location.get('lat', '?')}",
        f"├─ Longitude   : {location.get('lng', '?')}",
        f"├─ Sunrise     : {_format_utc_time(results.get('sunrise', '?'))}",
        f"├─ Sunset      : {_format_utc_time(results.get('sunset', '?'))}",
        f"├─ Solar Noon  : {_format_utc_time(results.get('solar_noon', '?'))}",
        f"├─ Day Length  : {_format_duration(results.get('day_length', 0))}",
        f"├─ Civil Twilight Begin : {_format_utc_time(results.get('civil_twilight_begin', '?'))}",
        f"├─ Civil Twilight End   : {_format_utc_time(results.get('civil_twilight_end', '?'))}",
        f"├─ Nautical Twilight Begin : {_format_utc_time(results.get('nautical_twilight_begin', '?'))}",
        f"├─ Nautical Twilight End   : {_format_utc_time(results.get('nautical_twilight_end', '?'))}",
        f"├─ Astronomical Twilight Begin : {_format_utc_time(results.get('astronomical_twilight_begin', '?'))}",
        f"└─ Astronomical Twilight End   : {_format_utc_time(results.get('astronomical_twilight_end', '?'))}",
    ]
    return "\n".join(lines)


# ── JSON ───────────────────────────────────────────────────────────

def to_json(data: Any) -> str:
    """Format any data as pretty-printed JSON."""
    return json.dumps(data, ensure_ascii=False, indent=2)
