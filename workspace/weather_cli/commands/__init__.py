"""Command modules for weather-cli."""

from weather_cli.commands.now import register as register_now
from weather_cli.commands.forecast import register as register_forecast
from weather_cli.commands.air_quality import register as register_air_quality
from weather_cli.commands.sun import register as register_sun

__all__ = [
    "register_now",
    "register_forecast",
    "register_air_quality",
    "register_sun",
]
