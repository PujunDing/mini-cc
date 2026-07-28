"""nearby CLI — 附近生活助手命令行工具.

用法:
    python near.py nearby -a "北京市海淀区中关村" -t 咖啡
    python near.py route -f "北京西站" -t "天安门" -m driving --poi 餐厅
    python near.py serve
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import Any

from .api import (
    load_api_key,
    run_nearby,
    run_route,
    generate_report,
    generate_route_report,
)

# ── 类型映射 ────────────────────────────────────────────────────────────

TYPE_MAP: dict[str, str] = {
    "餐厅": "餐厅",
    "咖啡": "咖啡",
    "医院": "医院",
    "restaurant": "餐厅",
    "coffee": "咖啡",
    "hospital": "医院",
    "美食": "美食",
    "购物": "购物",
    "加油站": "加油站",
    "超市": "超市",
}

ROUTE_MODE_MAP: dict[str, str] = {
    "driving": "driving",
    "walking": "walking",
    "transit": "transit",
    "bicycling": "bicycling",
    "驾车": "driving",
    "步行": "walking",
    "公交": "transit",
    "骑行": "bicycling",
}


def safe_filename(address: str) -> str:
    """将地址转换为安全的文件名."""
    return address.replace("/", "_").replace("\\", "_").replace(":", "_")[:50]


# ── nearby 子命令 ──────────────────────────────────────────────────────

def add_nearby_parser(subparsers: Any) -> None:
    """注册 nearby 子命令."""
    p = subparsers.add_parser("nearby", help="查找附近兴趣点与天气")
    p.add_argument("-a", "--address", required=True, help="查询地址")
    p.add_argument(
        "-t", "--type", required=True, choices=list(TYPE_MAP.keys()),
        help="兴趣类型: 餐厅/咖啡/医院/美食/购物/加油站/超市",
    )
    p.add_argument("-c", "--config", default="config.json", help="配置文件路径")


def cmd_nearby(args: argparse.Namespace) -> int:
    """执行 nearby 子命令."""
    poi_type = TYPE_MAP[args.type]

    try:
        api_key = load_api_key(args.config)
    except (FileNotFoundError, KeyError) as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 1

    print(f"🔍 正在查询: {args.address} → 类型: {poi_type}")

    try:
        report = run_nearby(api_key, args.address, poi_type)
    except RuntimeError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 2

    md = generate_report(report)
    filename = f"{safe_filename(args.address)}_report.md"
    with open(filename, "w", encoding="utf-8") as f:
        f.write(md)

    print(f"✅ 报告已保存: {filename}")
    print(f"   坐标: {report.location}")
    if report.weather:
        print(f"   天气: {report.weather.weather} {report.weather.temperature}℃")
    print(f"   找到 {len(report.pois)} 个{poi_type}")
    return 0


# ── route 子命令 ───────────────────────────────────────────────────────

def add_route_parser(subparsers: Any) -> None:
    """注册 route 子命令."""
    p = subparsers.add_parser("route", help="路径规划 + 沿途兴趣点")
    p.add_argument("-f", "--from", required=True, dest="from_addr",
                   help="起点地址")
    p.add_argument("-t", "--to", required=True, dest="to_addr",
                   help="终点地址")
    p.add_argument(
        "-m", "--mode", default="driving",
        choices=list(ROUTE_MODE_MAP.keys()),
        help="出行方式: driving/驾车, walking/步行, transit/公交, bicycling/骑行",
    )
    p.add_argument("--poi", default="餐厅",
                   choices=list(TYPE_MAP.keys()),
                   help="沿途 POI 类型")
    p.add_argument("-c", "--config", default="config.json", help="配置文件路径")


def cmd_route(args: argparse.Namespace) -> int:
    """执行 route 子命令."""
    route_type = ROUTE_MODE_MAP[args.mode]
    poi_type = TYPE_MAP.get(args.poi, args.poi)

    try:
        api_key = load_api_key(args.config)
    except (FileNotFoundError, KeyError) as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 1

    print(f"🚗 路径规划: {args.from_addr} → {args.to_addr}")
    print(f"   出行方式: {route_type}  |  沿途搜索: {poi_type}")

    try:
        route = run_route(api_key, args.from_addr, args.to_addr, route_type, poi_type)
    except RuntimeError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 2

    md = generate_route_report(route)
    filename = f"route_{safe_filename(args.from_addr)}_to_{safe_filename(args.to_addr)}.md"
    with open(filename, "w", encoding="utf-8") as f:
        f.write(md)

    print(f"✅ 路线报告已保存: {filename}")
    print(f"   总距离: {int(route.distance)/1000:.1f} km")
    print(f"   预计耗时: {int(route.duration)//60} 分钟")
    print(f"   沿途 {poi_type}: {len(route.pois_along)} 个")
    return 0


# ── serve 子命令 ───────────────────────────────────────────────────────

def add_serve_parser(subparsers: Any) -> None:
    """注册 serve 子命令."""
    p = subparsers.add_parser("serve", help="启动 Flask Web 服务")
    p.add_argument("--host", default="127.0.0.1", help="监听地址")
    p.add_argument("--port", type=int, default=5000, help="监听端口")
    p.add_argument("-c", "--config", default="config.json", help="配置文件路径")


def cmd_serve(args: argparse.Namespace) -> int:
    """启动 Flask Web 服务."""
    try:
        from .server import create_app
    except ImportError as e:
        print(f"[ERROR] 无法加载 Flask: {e}", file=sys.stderr)
        print("请安装: pip install flask", file=sys.stderr)
        return 1

    app = create_app(args.config)
    print(f"🌐 附近生活助手 Web 已启动: http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=True)
    return 0


# ── 主入口 ─────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    """构建完整 CLI 解析器."""
    parser = argparse.ArgumentParser(
        prog="nearby",
        description="附近生活助手 — 查找兴趣点、天气、路径规划",
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    add_nearby_parser(subparsers)
    add_route_parser(subparsers)
    add_serve_parser(subparsers)

    return parser


def run(argv: list[str] | None = None) -> int:
    """CLI 主入口."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "nearby":
        return cmd_nearby(args)
    elif args.command == "route":
        return cmd_route(args)
    elif args.command == "serve":
        return cmd_serve(args)
    else:
        parser.print_help()
        return 0
