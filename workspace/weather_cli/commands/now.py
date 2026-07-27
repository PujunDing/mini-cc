"""'now' subcommand: current weather."""

import sys
from argparse import ArgumentParser, Namespace, _SubParsersAction

from weather_cli.api import get_current, get_weather
from weather_cli.formatters import format_current, to_json


def execute(args: Namespace) -> int:
    """Run the 'now' command."""
    try:
        if args.json:
            data = get_weather(args.city)
            print(to_json(data))
        else:
            current = get_current(args.city)
            print(format_current(current))
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


def register(subparsers: _SubParsersAction) -> None:
    """Register the 'now' subcommand."""
    parser: ArgumentParser = subparsers.add_parser("now", help="Show current weather")
    parser.add_argument("city", help="City name (e.g. Beijing, London)")
    parser.set_defaults(func=execute)
