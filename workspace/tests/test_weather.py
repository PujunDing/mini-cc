"""Unit tests for weather-cli."""

import os
import unittest
from unittest.mock import patch, MagicMock
import json

from weather_cli.formatters import (
    format_current,
    format_forecast,
    format_air_quality,
    format_sun_times,
    to_json,
)
from weather_cli.api import (
    get_weather,
    get_current,
    get_forecast,
    get_air_quality,
    get_sun_times,
    geocode_city,
)


# ── Mock data ──────────────────────────────────────────────────────

MOCK_CURRENT = {
    "FeelsLikeC": "34",
    "cloudcover": "73",
    "humidity": "63",
    "pressure": "1007",
    "temp_C": "30",
    "uvIndex": "5",
    "visibility": "9",
    "weatherDesc": [{"value": "Patchy rain nearby"}],
    "winddir16Point": "SSE",
    "windspeedKmph": "4",
}

MOCK_FORECAST_DAYS = [
    {
        "date": "2026-07-26",
        "avgtempC": "29",
        "maxtempC": "34",
        "mintempC": "26",
        "astronomy": [{
            "sunrise": "05:07 AM",
            "sunset": "07:35 PM",
            "moon_phase": "Waxing Gibbous",
        }],
        "hourly": [
            {"weatherDesc": [{"value": "Clear"}]},
            {"weatherDesc": [{"value": "Sunny"}]},
            {"weatherDesc": [{"value": "Sunny"}]},
            {"weatherDesc": [{"value": "Sunny"}]},
            {"weatherDesc": [{"value": "Patchy rain nearby"}]},
            {"weatherDesc": [{"value": "Sunny"}]},
            {"weatherDesc": [{"value": "Clear"}]},
            {"weatherDesc": [{"value": "Clear"}]},
        ],
    },
    {
        "date": "2026-07-27",
        "avgtempC": "30",
        "maxtempC": "35",
        "mintempC": "25",
        "astronomy": [{
            "sunrise": "05:08 AM",
            "sunset": "07:34 PM",
            "moon_phase": "Waxing Gibbous",
        }],
        "hourly": [
            {"weatherDesc": [{"value": "Clear"}]},
            {"weatherDesc": [{"value": "Clear"}]},
            {"weatherDesc": [{"value": "Sunny"}]},
            {"weatherDesc": [{"value": "Sunny"}]},
            {"weatherDesc": [{"value": "Cloudy"}]},
            {"weatherDesc": [{"value": "Sunny"}]},
            {"weatherDesc": [{"value": "Clear"}]},
            {"weatherDesc": [{"value": "Clear"}]},
        ],
    },
]

MOCK_FULL_RESPONSE = {
    "current_condition": [MOCK_CURRENT],
    "weather": MOCK_FORECAST_DAYS,
    "nearest_area": [{
        "areaName": [{"value": "Beijing"}],
        "country": [{"value": "China"}],
        "latitude": "39.904",
        "longitude": "116.408",
    }],
}

MOCK_AQI_RESPONSE = {
    "status": "ok",
    "data": {
        "aqi": 85,
        "city": {"name": "Beijing"},
        "iaqi": {
            "pm25": {"v": 42.0},
            "pm10": {"v": 58.0},
            "o3": {"v": 30.0},
            "no2": {"v": 25.0},
            "so2": {"v": 8.0},
            "co": {"v": 0.8},
            "t": {"v": 22.0},
        },
    },
}

MOCK_SUN_RESPONSE = {
    "status": "OK",
    "results": {
        "sunrise": "2026-07-26T05:07:00+00:00",
        "sunset": "2026-07-26T19:35:00+00:00",
        "solar_noon": "2026-07-26T12:21:00+00:00",
        "day_length": 52080,
        "civil_twilight_begin": "2026-07-26T04:38:00+00:00",
        "civil_twilight_end": "2026-07-26T20:04:00+00:00",
        "nautical_twilight_begin": "2026-07-26T04:01:00+00:00",
        "nautical_twilight_end": "2026-07-26T20:41:00+00:00",
        "astronomical_twilight_begin": "2026-07-26T03:21:00+00:00",
        "astronomical_twilight_end": "2026-07-26T21:21:00+00:00",
    },
}


# ── Formatter tests ────────────────────────────────────────────────

class TestFormatters(unittest.TestCase):
    """Test the human-readable formatters."""

    def test_format_current(self):
        output = format_current(MOCK_CURRENT)
        self.assertIn("30°C", output)
        self.assertIn("Patchy rain nearby", output)
        self.assertIn("63%", output)
        self.assertIn("SSE", output)
        self.assertIn("4 km/h", output)

    def test_format_forecast(self):
        output = format_forecast(MOCK_FORECAST_DAYS)
        self.assertIn("2026-07-26", output)
        self.assertIn("2026-07-27", output)
        self.assertIn("29°C", output)
        self.assertIn("3-Day Forecast", output)
        self.assertIn("Sunrise", output)
        self.assertIn("Sunset", output)

    def test_format_current_missing_fields(self):
        output = format_current({})
        self.assertIn("?", output)

    def test_to_json(self):
        output = to_json({"key": "value"})
        parsed = json.loads(output)
        self.assertEqual(parsed, {"key": "value"})
        self.assertIn("\n", output)

    def test_format_air_quality(self):
        output = format_air_quality(MOCK_AQI_RESPONSE["data"])
        self.assertIn("85", output)
        self.assertIn("Beijing", output)
        self.assertIn("Moderate", output)
        self.assertIn("PM2.5", output)
        self.assertIn("42.0", output)
        self.assertIn("Ozone", output)

    def test_format_air_quality_missing_fields(self):
        output = format_air_quality({"aqi": "-", "city": {}, "iaqi": {}})
        self.assertIn("Air Quality", output)
        self.assertIn("?", output)

    def test_format_sun_times(self):
        location = {"city": "Beijing", "country": "China", "lat": 39.904, "lng": 116.408}
        output = format_sun_times(MOCK_SUN_RESPONSE["results"], location)
        self.assertIn("Beijing", output)
        self.assertIn("China", output)
        self.assertIn("Sunrise", output)
        self.assertIn("Sunset", output)
        self.assertIn("Day Length", output)

    def test_format_sun_times_no_country(self):
        location = {"city": "Tokyo", "country": "", "lat": 35.676, "lng": 139.650}
        output = format_sun_times(MOCK_SUN_RESPONSE["results"], location)
        self.assertIn("Tokyo", output)


# ── API tests (wttr.in) ────────────────────────────────────────────

class TestAPI(unittest.TestCase):
    """Test the API client functions with mocked HTTP."""

    @patch("weather_cli.api._fetch_json")
    def test_get_current(self, mock_fetch):
        mock_fetch.return_value = MOCK_FULL_RESPONSE
        result = get_current("Beijing")
        self.assertEqual(result["temp_C"], "30")
        self.assertEqual(result["humidity"], "63")

    @patch("weather_cli.api._fetch_json")
    def test_get_forecast(self, mock_fetch):
        mock_fetch.return_value = MOCK_FULL_RESPONSE
        result = get_forecast("Beijing")
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["date"], "2026-07-26")

    @patch("weather_cli.api._fetch_json")
    def test_get_weather_error(self, mock_fetch):
        mock_fetch.side_effect = Exception("Network error")
        with self.assertRaises(Exception) as ctx:
            get_weather("InvalidCity!")
        self.assertIn("Network error", str(ctx.exception))


# ── API tests (aqicn) ──────────────────────────────────────────────

class TestAirQualityAPI(unittest.TestCase):
    """Test air quality API client."""

    @patch("weather_cli.api._fetch_json")
    @patch.dict(os.environ, {"AQICN_TOKEN": "test-token-123"})
    def test_get_air_quality(self, mock_fetch):
        mock_fetch.return_value = MOCK_AQI_RESPONSE
        result = get_air_quality("Beijing")
        self.assertEqual(result["aqi"], 85)
        self.assertEqual(result["city"]["name"], "Beijing")

    @patch("weather_cli.api._fetch_json")
    @patch.dict(os.environ, {"AQICN_TOKEN": "test-token"})
    def test_get_air_quality_api_error(self, mock_fetch):
        mock_fetch.return_value = {"status": "error", "data": "Invalid city"}
        with self.assertRaises(RuntimeError) as ctx:
            get_air_quality("!INVALID!")
        self.assertIn("API error", str(ctx.exception))

    def test_get_air_quality_missing_token(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError) as ctx:
                get_air_quality("Beijing")
            self.assertIn("AQICN_TOKEN", str(ctx.exception))


# ── API tests (sunrise-sunset) ─────────────────────────────────────

class TestSunAPI(unittest.TestCase):
    """Test sunrise/sunset API client."""

    @patch("weather_cli.api._fetch_json")
    def test_get_sun_times(self, mock_fetch):
        mock_fetch.return_value = MOCK_SUN_RESPONSE
        result = get_sun_times(39.904, 116.408)
        self.assertIn("sunrise", result)
        self.assertIn("sunset", result)
        self.assertIn("day_length", result)

    @patch("weather_cli.api._fetch_json")
    def test_get_sun_times_with_date(self, mock_fetch):
        mock_fetch.return_value = MOCK_SUN_RESPONSE
        result = get_sun_times(39.904, 116.408, date="2026-12-21")
        self.assertIn("sunrise", result)

    @patch("weather_cli.api._fetch_json")
    def test_get_sun_times_api_error(self, mock_fetch):
        mock_fetch.return_value = {"status": "INVALID_REQUEST", "results": {}}
        with self.assertRaises(RuntimeError) as ctx:
            get_sun_times(999, 999)
        self.assertIn("API error", str(ctx.exception))

    @patch("weather_cli.api.get_weather")
    def test_geocode_city(self, mock_get_weather):
        mock_get_weather.return_value = MOCK_FULL_RESPONSE
        result = geocode_city("Beijing")
        self.assertEqual(result["lat"], 39.904)
        self.assertEqual(result["lng"], 116.408)
        self.assertEqual(result["city"], "Beijing")
        self.assertEqual(result["country"], "China")

    @patch("weather_cli.api.get_weather")
    def test_geocode_city_no_nearest_area(self, mock_get_weather):
        mock_get_weather.return_value = {"nearest_area": []}
        result = geocode_city("Unknown")
        self.assertEqual(result["lat"], 0.0)
        self.assertEqual(result["lng"], 0.0)


# ── Command dispatch tests ─────────────────────────────────────────

class TestCommands(unittest.TestCase):
    """Test command execute functions directly (no argparse)."""

    def _fake_args(self, **kwargs):
        """Create a mock argparse.Namespace."""
        ns = MagicMock()
        ns.json = False
        ns.city = "TestCity"
        for k, v in kwargs.items():
            setattr(ns, k, v)
        return ns

    @patch("weather_cli.commands.now.get_current")
    def test_now_execute(self, mock_get_current):
        from weather_cli.commands.now import execute
        mock_get_current.return_value = MOCK_CURRENT
        result = execute(self._fake_args())
        self.assertEqual(result, 0)

    @patch("weather_cli.commands.now.get_current")
    def test_now_execute_error(self, mock_get_current):
        from weather_cli.commands.now import execute
        mock_get_current.side_effect = RuntimeError("Boom")
        result = execute(self._fake_args())
        self.assertEqual(result, 1)

    @patch("weather_cli.commands.forecast.get_forecast")
    def test_forecast_execute(self, mock_get_forecast):
        from weather_cli.commands.forecast import execute
        mock_get_forecast.return_value = MOCK_FORECAST_DAYS
        result = execute(self._fake_args())
        self.assertEqual(result, 0)

    @patch("weather_cli.commands.air_quality.get_air_quality")
    def test_air_quality_execute(self, mock_get_aq):
        from weather_cli.commands.air_quality import execute
        mock_get_aq.return_value = MOCK_AQI_RESPONSE["data"]
        result = execute(self._fake_args())
        self.assertEqual(result, 0)

    @patch("weather_cli.commands.air_quality.get_air_quality")
    def test_air_quality_execute_json(self, mock_get_aq):
        from weather_cli.commands.air_quality import execute
        mock_get_aq.return_value = MOCK_AQI_RESPONSE["data"]
        result = execute(self._fake_args(json=True))
        self.assertEqual(result, 0)

    @patch("weather_cli.commands.air_quality.get_air_quality")
    def test_air_quality_execute_error(self, mock_get_aq):
        from weather_cli.commands.air_quality import execute
        mock_get_aq.side_effect = RuntimeError("No token")
        result = execute(self._fake_args())
        self.assertEqual(result, 1)

    @patch("weather_cli.commands.sun.get_sun_times")
    @patch("weather_cli.commands.sun.geocode_city")
    def test_sun_execute(self, mock_geocode, mock_sun):
        from weather_cli.commands.sun import execute
        mock_geocode.return_value = {
            "lat": 39.904, "lng": 116.408,
            "city": "Beijing", "country": "China",
        }
        mock_sun.return_value = MOCK_SUN_RESPONSE["results"]
        result = execute(self._fake_args(date="today"))
        self.assertEqual(result, 0)

    @patch("weather_cli.commands.sun.get_sun_times")
    @patch("weather_cli.commands.sun.geocode_city")
    def test_sun_execute_json(self, mock_geocode, mock_sun):
        from weather_cli.commands.sun import execute
        mock_geocode.return_value = {
            "lat": 39.904, "lng": 116.408,
            "city": "Beijing", "country": "China",
        }
        mock_sun.return_value = MOCK_SUN_RESPONSE["results"]
        result = execute(self._fake_args(json=True, date="today"))
        self.assertEqual(result, 0)

    @patch("weather_cli.commands.sun.geocode_city")
    def test_sun_execute_error(self, mock_geocode):
        from weather_cli.commands.sun import execute
        mock_geocode.side_effect = RuntimeError("Geocode failed")
        result = execute(self._fake_args(date="today"))
        self.assertEqual(result, 1)


# ── Main entry-point tests ─────────────────────────────────────────

class TestMain(unittest.TestCase):
    """Test the main() dispatch logic."""

    @patch("weather_cli.commands.now.execute")
    def test_main_dispatches_to_now(self, mock_execute):
        from weather_cli.main import main
        mock_execute.return_value = 0
        with patch.object(__import__("sys"), "argv", ["weather", "now", "Beijing"]):
            result = main()
        self.assertEqual(result, 0)
        mock_execute.assert_called_once()

    @patch("weather_cli.commands.forecast.execute")
    def test_main_dispatches_to_forecast(self, mock_execute):
        from weather_cli.main import main
        mock_execute.return_value = 0
        with patch.object(__import__("sys"), "argv", ["weather", "forecast", "Tokyo"]):
            result = main()
        self.assertEqual(result, 0)
        mock_execute.assert_called_once()

    @patch("weather_cli.commands.air_quality.execute")
    def test_main_dispatches_to_air_quality(self, mock_execute):
        from weather_cli.main import main
        mock_execute.return_value = 0
        with patch.object(__import__("sys"), "argv", ["weather", "air-quality", "Delhi"]):
            result = main()
        self.assertEqual(result, 0)
        mock_execute.assert_called_once()

    @patch("weather_cli.commands.sun.execute")
    def test_main_dispatches_to_sun(self, mock_execute):
        from weather_cli.main import main
        mock_execute.return_value = 0
        with patch.object(__import__("sys"), "argv", ["weather", "sun", "Paris"]):
            result = main()
        self.assertEqual(result, 0)
        mock_execute.assert_called_once()

    @patch("weather_cli.commands.now.execute")
    def test_main_passes_json_flag(self, mock_execute):
        from weather_cli.main import main
        mock_execute.return_value = 0
        with patch.object(__import__("sys"), "argv", ["weather", "--json", "now", "Beijing"]):
            result = main()
        self.assertEqual(result, 0)
        # Verify the execute was called with args that have json=True
        call_args = mock_execute.call_args[0][0]
        self.assertTrue(call_args.json)


if __name__ == "__main__":
    unittest.main()
