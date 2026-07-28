"""高德地图 REST API 客户端：geocode → POI → 天气 → 路径规划."""

from __future__ import annotations

import json
import urllib.request
import urllib.parse
from typing import Any

from .models import (
    Location,
    POI,
    WeatherInfo,
    NearbyReport,
    RouteStep,
    RouteInfo,
)


def load_api_key(config_path: str = "config.json") -> str:
    """加载高德 API Key — 优先使用 AMAP_KEY 环境变量，其次读取 config.json."""
    import os
    env_key = os.environ.get("AMAP_KEY")
    if env_key:
        return env_key
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        return cfg["mcp_servers"]["gaode"]["key"]
    except FileNotFoundError:
        raise FileNotFoundError(
            f"配置文件 {config_path} 不存在，请创建 config.json 并配置高德 API Key。\n"
            '参照格式: {"mcp_servers": {"gaode": {"key": "your-key"}}}'
        )
    except (KeyError, TypeError):
        raise KeyError(
            f"配置文件 {config_path} 中缺少 mcp_servers.gaode.key 配置。\n"
            '参照格式: {"mcp_servers": {"gaode": {"key": "your-key"}}}'
        )


def _call_gaode(api_key: str, path: str, params: dict[str, str]) -> dict[str, Any]:
    """调用高德 REST API 并返回 JSON 结果."""
    params["key"] = api_key
    url = f"https://restapi.amap.com{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "nearby-cli/2.0"})
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


# ── geocode ────────────────────────────────────────────────────────────

def geocode(api_key: str, address: str) -> tuple[Location, str, str]:
    """将地址转换为坐标，返回 (Location, adcode, city)."""
    data = _call_gaode(api_key, "/v3/geocode/geo", {"address": address})
    if data.get("status") != "1" or not data.get("geocodes"):
        raise RuntimeError(f"Geocode 失败: {data.get('info', 'unknown error')}")

    gc = data["geocodes"][0]
    lng_str, lat_str = gc["location"].split(",")
    location = Location(lng=float(lng_str), lat=float(lat_str))
    adcode = gc.get("adcode", "")
    city = gc.get("city", "")
    return location, adcode, city


# ── POI 搜索 ──────────────────────────────────────────────────────────

def search_poi(
    api_key: str,
    keywords: str,
    location: Location,
    radius: int = 3000,
    offset: int = 10,
) -> list[POI]:
    """搜索周边兴趣点."""
    data = _call_gaode(
        api_key,
        "/v3/place/around",
        {
            "keywords": keywords,
            "location": str(location),
            "radius": str(radius),
            "offset": str(offset),
        },
    )
    if data.get("status") != "1":
        raise RuntimeError(f"POI 搜索失败: {data.get('info', 'unknown error')}")

    pois: list[POI] = []
    for p in data.get("pois", []):
        pois.append(
            POI(
                name=p.get("name", ""),
                address=p.get("address", ""),
                location=p.get("location", ""),
                distance=p.get("distance", ""),
                poi_type=p.get("type", ""),
            )
        )
    return pois


def search_poi_along_route(
    api_key: str,
    keywords: str,
    waypoints: list[Location],
    radius: int = 1000,
    offset: int = 5,
) -> list[POI]:
    """沿路线关键点搜索 POI，去重合并."""
    seen: set[str] = set()
    result: list[POI] = []

    for wp in waypoints[:10]:  # 最多取 10 个关键点避免请求过多
        try:
            pois = search_poi(api_key, keywords, wp, radius=radius, offset=offset)
            for p in pois:
                if p.name not in seen:
                    seen.add(p.name)
                    result.append(p)
        except RuntimeError:
            continue

    # 按距离排序
    result.sort(key=lambda x: int(x.distance) if x.distance.isdigit() else 999999)
    return result[:offset * 2]  # 返回去重后的前 N 条


# ── 天气 ────────────────────────────────────────────────────────────────

def get_weather(api_key: str, adcode: str) -> WeatherInfo:
    """查询城市天气."""
    data = _call_gaode(api_key, "/v3/weather/weatherInfo", {"city": adcode})
    if data.get("status") != "1" or not data.get("lives"):
        raise RuntimeError(f"天气查询失败: {data.get('info', 'unknown error')}")

    live = data["lives"][0]
    return WeatherInfo(
        city=live.get("city", ""),
        weather=live.get("weather", ""),
        temperature=live.get("temperature", ""),
        humidity=live.get("humidity", ""),
        winddirection=live.get("winddirection", ""),
        windpower=live.get("windpower", ""),
    )


# ── 路径规划 ──────────────────────────────────────────────────────────

ROUTE_TYPE_PATH: dict[str, str] = {
    "driving": "/v3/direction/driving",
    "walking": "/v3/direction/walking",
    "transit": "/v3/direction/transit/integrated",
    "bicycling": "/v3/direction/bicycling",
}


def direction(
    api_key: str,
    origin: Location,
    destination: Location,
    route_type: str = "driving",
) -> tuple[list[RouteStep], str, str, str, list[Location]]:
    """路径规划，返回 (steps, distance, duration, traffic_status, waypoints).

    Args:
        api_key: 高德 API Key
        origin: 起点坐标
        destination: 终点坐标
        route_type: driving/walking/transit/bicycling

    Returns:
        (steps, distance, duration, traffic_status, waypoints)
    """
    path = ROUTE_TYPE_PATH.get(route_type, ROUTE_TYPE_PATH["driving"])

    params: dict[str, str] = {
        "origin": str(origin),
        "destination": str(destination),
        "extensions": "all",
    }
    # 公交模式需要城市信息
    if route_type == "transit":
        params["city1"] = ""
        params["city2"] = ""

    data = _call_gaode(api_key, path, params)
    if data.get("status") != "1":
        raise RuntimeError(f"路径规划失败: {data.get('info', 'unknown error')}")

    route = data["route"]
    paths = route.get("paths", [])
    if not paths:
        raise RuntimeError("未找到可用路径")

    best = paths[0]
    distance = best.get("distance", "0")
    duration = best.get("duration", "0")

    # 路况状态 (仅驾车)
    traffic_status = ""
    if route_type == "driving" and "traffic" in best:
        traffic_status = best.get("traffic", {}).get("status", "")

    steps: list[RouteStep] = []
    waypoints: list[Location] = []

    for step in best.get("steps", []):
        polyline = step.get("polyline", "")
        # 从 polyline 提取途经点
        if polyline:
            coords = polyline.split(";")
            for i, coord in enumerate(coords):
                if i % max(1, len(coords) // 8) == 0:  # 每段取约8个点
                    try:
                        lng_s, lat_s = coord.split(",")
                        waypoints.append(Location(lng=float(lng_s), lat=float(lat_s)))
                    except (ValueError, IndexError):
                        pass

        steps.append(
            RouteStep(
                instruction=step.get("instruction", ""),
                road=step.get("road", ""),
                distance=step.get("distance", "0"),
                duration=step.get("duration", "0"),
                polyline=polyline,
                action=step.get("action", ""),
            )
        )

    return steps, distance, duration, traffic_status, waypoints


def run_nearby(api_key: str, address: str, poi_type: str) -> NearbyReport:
    """执行完整 nearby 流程：geocode → POI → 天气."""
    location, adcode, city = geocode(api_key, address)
    pois = search_poi(api_key, keywords=poi_type, location=location)
    weather = get_weather(api_key, adcode)

    return NearbyReport(
        address=address,
        location=location,
        adcode=adcode,
        city=city,
        pois=pois,
        weather=weather,
    )


def run_route(
    api_key: str,
    from_addr: str,
    to_addr: str,
    route_type: str = "driving",
    poi_type: str = "餐厅",
) -> RouteInfo:
    """执行完整路线规划流程：geocode × 2 → 路径规划 → 沿途 POI."""
    # 1. Geocode 两个地址
    origin_loc, origin_adcode, origin_city = geocode(api_key, from_addr)
    dest_loc, dest_adcode, dest_city = geocode(api_key, to_addr)

    # 2. 路径规划
    steps, distance, duration, traffic_status, waypoints = direction(
        api_key, origin_loc, dest_loc, route_type
    )

    # 3. 沿途 POI
    pois_along = search_poi_along_route(api_key, poi_type, waypoints)

    return RouteInfo(
        origin=from_addr,
        destination=to_addr,
        origin_location=origin_loc,
        destination_location=dest_loc,
        route_type=route_type,
        distance=distance,
        duration=duration,
        traffic_status=traffic_status,
        steps=steps,
        pois_along=pois_along,
    )


# ── 报告生成 ───────────────────────────────────────────────────────────

def generate_report(report: NearbyReport) -> str:
    """生成 Markdown 报告."""
    lines: list[str] = []
    lines.append("# 🌍 附近查询报告")
    lines.append("")
    lines.append(f"**查询地址**: {report.address}  ")
    lines.append(f"**坐标**: {report.location}  ")
    lines.append(f"**所在城市**: {report.city} (adcode: {report.adcode})  ")
    lines.append("")

    if report.weather:
        w = report.weather
        lines.append("## 🌤 天气")
        lines.append("")
        lines.append(
            f"| 城市 | 天气 | 温度(℃) | 湿度 | 风向 | 风力 |\n"
            f"|------|------|---------|------|------|------|\n"
            f"| {w.city} | {w.weather} | {w.temperature} | {w.humidity} | "
            f"{w.winddirection} | {w.windpower} |"
        )
        lines.append("")

    lines.append("## 📍 附近兴趣点")
    lines.append("")
    if report.pois:
        lines.append(
            f"| # | 名称 | 地址 | 距离(m) |\n"
            f"|---|------|------|---------|"
        )
        for i, poi in enumerate(report.pois, 1):
            lines.append(f"| {i} | {poi.name} | {poi.address} | {poi.distance} |")
    else:
        lines.append("未找到相关兴趣点。")
    lines.append("")

    lines.append("---  ")
    lines.append("*报告由 nearby CLI 自动生成*  ")
    return "\n".join(lines)


def generate_route_report(route: RouteInfo) -> str:
    """生成路径规划 Markdown 报告."""
    lines: list[str] = []
    lines.append("# 🚗 路径规划报告")
    lines.append("")
    lines.append(f"**起点**: {route.origin} ({route.origin_location})  ")
    lines.append(f"**终点**: {route.destination} ({route.destination_location})  ")
    lines.append(f"**出行方式**: {route.route_type}  ")
    lines.append(f"**总距离**: {int(route.distance)/1000:.1f} km  ")
    lines.append(f"**预计耗时**: {int(route.duration)//60} 分钟  ")

    # 路况
    traffic_map = {"0": "未知", "1": "畅通", "2": "缓行", "3": "拥堵", "4": "严重拥堵"}
    if route.traffic_status:
        lines.append(f"**路况**: {traffic_map.get(route.traffic_status, route.traffic_status)}  ")
    lines.append("")

    # 导航步骤
    lines.append("## 🧭 导航步骤")
    lines.append("")
    for i, step in enumerate(route.steps, 1):
        lines.append(
            f"{i}. {step.instruction} "
            f"(*{step.road}*, {int(step.distance)}m)"
        )
    lines.append("")

    # 沿途 POI
    lines.append("## 📍 沿途兴趣点")
    lines.append("")
    if route.pois_along:
        lines.append(
            f"| # | 名称 | 地址 | 类型 |\n"
            f"|---|------|------|------|"
        )
        for i, poi in enumerate(route.pois_along, 1):
            lines.append(f"| {i} | {poi.name} | {poi.address} | {poi.poi_type} |")
    else:
        lines.append("未找到沿途兴趣点。")
    lines.append("")

    lines.append("---  ")
    lines.append("*报告由 nearby route CLI 自动生成*  ")
    return "\n".join(lines)
