"""nearby — 附近生活助手：POI 搜索、天气、路径规划、Web 服务."""

from .models import (
    Location,
    POI,
    WeatherInfo,
    NearbyReport,
    RouteStep,
    RouteInfo,
)
from .api import (
    load_api_key,
    geocode,
    search_poi,
    get_weather,
    direction,
    search_poi_along_route,
    run_nearby,
    run_route,
    generate_report,
    generate_route_report,
)

__version__ = "2.0.0"

__all__ = [
    "Location",
    "POI",
    "WeatherInfo",
    "NearbyReport",
    "RouteStep",
    "RouteInfo",
    "load_api_key",
    "geocode",
    "search_poi",
    "get_weather",
    "direction",
    "search_poi_along_route",
    "run_nearby",
    "run_route",
    "generate_report",
    "generate_route_report",
]
