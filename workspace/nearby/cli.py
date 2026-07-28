"""nearby CLI — 查找附近兴趣点与天气，生成 Markdown 报告.

用法:
    python -m nearby.cli --address "北京市海淀区中关村" --type 咖啡
    python -m nearby.cli -a "上海市浦东新区陆家嘴" -t 餐厅
"""

from __future__ import annotations

import argparse
import os
import sys

from .api import load_api_key, run_nearby, generate_report

# 支持的兴趣类型映射
TYPE_MAP: dict[str, str] = {
    "餐厅": "餐厅",
    "咖啡": "咖啡",
    "医院": "医院",
    "restaurant": "餐厅",
    "coffee": "咖啡",
    "hospital": "医院",
}


def safe_filename(address: str) -> str:
    """将地址转换为安全的文件名."""
    return address.replace("/", "_").replace("\\", "_").replace(":", "_")[:50]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """解析命令行参数."""
    parser = argparse.ArgumentParser(
        prog="nearby",
        description="查找地址附近的兴趣点并生成 Markdown 报告",
        epilog="示例: nearby -a '北京市海淀区中关村' -t 咖啡",
    )
    parser.add_argument(
        "-a",
        "--address",
        required=True,
        help="查询地址 (例如: 北京市海淀区中关村)",
    )
    parser.add_argument(
        "-t",
        "--type",
        required=True,
        choices=list(TYPE_MAP.keys()),
        help="兴趣类型: 餐厅/咖啡/医院 (或英文: restaurant/coffee/hospital)",
    )
    parser.add_argument(
        "-c",
        "--config",
        default="config.json",
        help="配置文件路径 (默认: config.json)",
    )
    return parser.parse_args(argv)


def run() -> int:
    """CLI 入口，返回退出码."""
    args = parse_args()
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
    print(f"   天气: {report.weather.weather if report.weather else 'N/A'} "
          f"{report.weather.temperature if report.weather else ''}℃")
    print(f"   找到 {len(report.pois)} 个{poi_type}")

    return 0


if __name__ == "__main__":
    sys.exit(run())
