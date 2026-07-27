"""'forecast' subcommand: 3-day forecast."""

import sys
from argparse import ArgumentParser, Namespace, _SubParsersAction

from weather_cli.api import get_forecast, get_weather
from weather_cli.formatters import format_forecast, to_json


def execute(args: Namespace) -> int:
    """Run the 'forecast' command."""
    try:
        if args.json:
            data = get_weather(args.city)
            print(to_json(data))
        else:
            forecast = get_forecast(args.city)
            print(format_forecast(forecast))
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


def register(subparsers: _SubParsersAction) -> None:
    """Register the 'forecast' subcommand."""
    parser: ArgumentParser = subparsers.add_parser(
        "forecast", help="Show 3-day forecast"
    )
    parser.add_argument("city", help="City name (e.g. Beijing, London)")
    parser.set_defaults(func=execute)
