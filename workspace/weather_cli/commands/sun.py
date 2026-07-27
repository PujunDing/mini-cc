"""'sun' subcommand: sunrise and sunset times."""

import sys
from argparse import ArgumentParser, Namespace, _SubParsersAction

from weather_cli.api import get_sun_times, geocode_city
from weather_cli.formatters import format_sun_times, to_json


def execute(args: Namespace) -> int:
    """Run the 'sun' command."""
    try:
        location = geocode_city(args.city)
        results = get_sun_times(
            location["lat"], location["lng"], date=getattr(args, "date", "today")
        )
        if args.json:
            output = {"location": location, "sun_times": results}
            print(to_json(output))
        else:
            print(format_sun_times(results, location))
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


def register(subparsers: _SubParsersAction) -> None:
    """Register the 'sun' subcommand."""
    parser: ArgumentParser = subparsers.add_parser(
        "sun", help="Show sunrise and sunset times"
    )
    parser.add_argument("city", help="City name (e.g. Beijing, London)")
    parser.add_argument(
        "--date",
        default="today",
        help="Date in YYYY-MM-DD format (default: today)",
    )
    parser.set_defaults(func=execute)
