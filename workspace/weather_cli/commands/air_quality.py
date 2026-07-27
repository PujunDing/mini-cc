"""'air-quality' subcommand: air quality index."""

import sys
from argparse import ArgumentParser, Namespace, _SubParsersAction

from weather_cli.api import get_air_quality
from weather_cli.formatters import format_air_quality, to_json


def execute(args: Namespace) -> int:
    """Run the 'air-quality' command."""
    try:
        data = get_air_quality(args.city)
        if args.json:
            print(to_json(data))
        else:
            print(format_air_quality(data))
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


def register(subparsers: _SubParsersAction) -> None:
    """Register the 'air-quality' subcommand."""
    parser: ArgumentParser = subparsers.add_parser(
        "air-quality", help="Show air quality index (requires AQICN_TOKEN env var)"
    )
    parser.add_argument("city", help="City name (e.g. Beijing, London)")
    parser.set_defaults(func=execute)
