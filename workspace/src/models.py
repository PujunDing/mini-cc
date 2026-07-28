"""nearby 数据模型：坐标、POI、天气、路径规划."""

from __future__ import annotations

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
    location: str          # "lng,lat"
    distance: str = ""     # 距离(米)
    poi_type: str = ""     # 类型(餐饮/购物等)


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


@dataclass
class RouteStep:
    """路径规划中的一个步骤."""

    instruction: str       # 导航指令
    road: str              # 道路名称
    distance: str          # 距离(米)
    duration: str          # 耗时(秒)
    polyline: str          # 坐标串(用于画线)
    action: str = ""       # 动作(左转/右转等)


@dataclass
class RouteInfo:
    """路径规划结果."""

    origin: str            # 起点地址
    destination: str       # 终点地址
    origin_location: Location
    destination_location: Location
    route_type: str        # driving/walking/transit/bicycling
    distance: str          # 总距离(米)
    duration: str          # 总耗时(秒)
    traffic_status: str = ""  # 路况描述(驾车时有)
    steps: list[RouteStep] = field(default_factory=list)
    pois_along: list[POI] = field(default_factory=list)  # 沿途 POI


@dataclass
class RouteSearchResult:
    """路径+沿途POI 完整结果."""

    route: RouteInfo
    pois: list[POI] = field(default_factory=list)
