"""Main entry point for the weather-cli tool."""

import argparse
import sys

# Fix encoding on Windows terminals that default to GBK
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from weather_cli.commands import (
    register_now,
    register_forecast,
    register_air_quality,
    register_sun,
)


def main() -> int:
    """Entry point: register subcommands and dispatch via args.func."""
    parser = argparse.ArgumentParser(
        prog="weather",
        description="Query weather information via wttr.in",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output raw JSON data",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # Register all subcommands
    register_now(subparsers)
    register_forecast(subparsers)
    register_air_quality(subparsers)
    register_sun(subparsers)

    args = parser.parse_args()

    # Dispatch to the command's execute function (set via set_defaults)
    try:
        return args.func(args)
    except AttributeError:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
