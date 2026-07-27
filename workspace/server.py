"""Flask REST API server for weather data with SQLite caching."""

from flask import Flask, jsonify, request, render_template

from weather_cli.api import (
    get_current,
    get_forecast,
    get_air_quality,
    get_sun_times,
    geocode_city,
)
from cache import get as cache_get, set as cache_set

app = Flask(__name__)

# ── CORS helper ────────────────────────────────────────────────────

def _cors(response):
    """Add CORS headers to every response."""
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    return response


@app.after_request
def _add_cors(response):
    return _cors(response)


@app.before_request
def _handle_preflight():
    if request.method == "OPTIONS":
        return _cors(app.make_default_options_response())


# ── Route helper ───────────────────────────────────────────────────

def _cached_or_fetch(cache_key, fetch_fn, *args):
    """Return cached data or fetch fresh, caching the result."""
    cached = cache_get(cache_key)
    if cached is not None:
        return cached, True  # (data, from_cache)
    data = fetch_fn(*args)
    cache_set(cache_key, data)
    return data, False


# ── REST endpoints ─────────────────────────────────────────────────

@app.route("/api/weather/<city>")
def api_weather(city):
    """Current weather for a city."""
    try:
        data, from_cache = _cached_or_fetch(f"weather:{city}", get_current, city)
        result = {"city": city, "current": data, "from_cache": from_cache}
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/forecast/<city>")
def api_forecast(city):
    """3-day forecast for a city."""
    try:
        data, from_cache = _cached_or_fetch(f"forecast:{city}", get_forecast, city)
        result = {"city": city, "forecast": data, "from_cache": from_cache}
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/air/<city>")
def api_air(city):
    """Air quality for a city."""
    try:
        data, from_cache = _cached_or_fetch(f"air:{city}", get_air_quality, city)
        result = {"city": city, "air_quality": data, "from_cache": from_cache}
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/sun/<city>")
def api_sun(city):
    """Sunrise/sunset times for a city."""
    try:
        location = _cached_or_fetch(f"geocode:{city}", geocode_city, city)[0]
        sun_data, from_cache = _cached_or_fetch(
            f"sun:{city}", get_sun_times, location["lat"], location["lng"]
        )
        result = {
            "city": city,
            "location": location,
            "sun_times": sun_data,
            "from_cache": from_cache,
        }
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ── Frontend ───────────────────────────────────────────────────────

@app.route("/")
def index():
    """Serve the single-page frontend."""
    return render_template("index.html")


# ── Main ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
