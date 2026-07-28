"""高德地图 REST API 客户端：geocode → POI 搜索 → 天气查询."""

from __future__ import annotations

import json
import urllib.request
import urllib.parse
from dataclasses import dataclass, field


@dataclass
class Location:
    """经纬度坐标."""

    lng: float
    lat: float

    def __str__(self) -> str:
        return f"{self.lng:.6f},{self.lat:.6f}"


@dataclass
class POI:
    """兴趣点."""

    name: str
    address: str
    location: str
    distance: str = ""


@dataclass
class WeatherInfo:
    """天气信息."""

    city: str
    weather: str
    temperature: str
    humidity: str
    winddirection: str
    windpower: str


@dataclass
class NearbyReport:
    """附近查询完整报告."""

    address: str
    location: Location
    adcode: str
    city: str
    pois: list[POI] = field(default_factory=list)
    weather: WeatherInfo | None = None


def load_api_key(config_path: str = "config.json") -> str:
    """从 config.json 加载高德 API Key.

    Args:
        config_path: 配置文件路径，默认 workspace 根下的 config.json

    Returns:
        高德 API Key 字符串

    Raises:
        FileNotFoundError: 配置文件不存在
        KeyError: 配置中缺少 API key
    """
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


def _call_gaode(api_key: str, path: str, params: dict[str, str]) -> dict:
    """调用高德 REST API 并返回 JSON 结果.

    Args:
        api_key: 高德 API Key
        path: API 路径 (如 /v3/geocode/geo)
        params: 查询参数 (不含 key)

    Returns:
        API 响应 JSON dict
    """
    params["key"] = api_key
    url = f"https://restapi.amap.com{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "nearby-cli/1.0"})
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


def geocode(api_key: str, address: str) -> tuple[Location, str, str]:
    """将地址转换为坐标，返回 (Location, adcode, city).

    Args:
        api_key: 高德 API Key
        address: 地址字符串

    Returns:
        (Location, adcode, city) 三元组

    Raises:
        RuntimeError: geocode 失败
    """
    data = _call_gaode(api_key, "/v3/geocode/geo", {"address": address})
    if data.get("status") != "1" or not data.get("geocodes"):
        raise RuntimeError(f"Geocode 失败: {data.get('info', 'unknown error')}")

    gc = data["geocodes"][0]
    lng_str, lat_str = gc["location"].split(",")
    location = Location(lng=float(lng_str), lat=float(lat_str))
    adcode = gc.get("adcode", "")
    city = gc.get("city", "")
    return location, adcode, city


def search_poi(
    api_key: str,
    keywords: str,
    location: Location,
    radius: int = 3000,
    offset: int = 10,
) -> list[POI]:
    """搜索周边兴趣点.

    Args:
        api_key: 高德 API Key
        keywords: 搜索关键词 (如 餐厅/咖啡/医院)
        location: 中心点坐标
        radius: 搜索半径 (米)
        offset: 返回结果数量

    Returns:
        POI 列表
    """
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
            )
        )
    return pois


def get_weather(api_key: str, adcode: str) -> WeatherInfo:
    """查询城市天气.

    Args:
        api_key: 高德 API Key
        adcode: 行政区划代码

    Returns:
        WeatherInfo

    Raises:
        RuntimeError: 天气查询失败
    """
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


def generate_report(report: NearbyReport) -> str:
    """生成 Markdown 报告内容.

    Args:
        report: NearbyReport 对象

    Returns:
        Markdown 格式的报告字符串
    """
    lines: list[str] = []
    lines.append(f"# 附近查询报告")
    lines.append("")
    lines.append(f"**查询地址**: {report.address}  ")
    lines.append(f"**坐标**: {report.location}  ")
    lines.append(f"**所在城市**: {report.city} (adcode: {report.adcode})  ")
    lines.append("")

    # 天气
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

    # POI
    keyword = report.address  # 作为默认，实际上类型是 poi 关键词
    lines.append("## 📍 附近兴趣点")
    lines.append("")
    if report.pois:
        lines.append(
            f"| # | 名称 | 地址 | 距离(m) |\n"
            f"|---|------|------|---------|"
        )
        for i, poi in enumerate(report.pois, 1):
            lines.append(
                f"| {i} | {poi.name} | {poi.address} | {poi.distance} |"
            )
    else:
        lines.append("未找到相关兴趣点。")
    lines.append("")

    lines.append(f"---  ")
    lines.append(f"*报告由 nearby CLI 自动生成*  ")

    return "\n".join(lines)


def run_nearby(
    api_key: str, address: str, poi_type: str
) -> NearbyReport:
    """执行完整 nearby 流程：geocode → POI → 天气.

    Args:
        api_key: 高德 API Key
        address: 查询地址
        poi_type: 兴趣类型 (餐厅/咖啡/医院)

    Returns:
        NearbyReport 完整报告
    """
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
