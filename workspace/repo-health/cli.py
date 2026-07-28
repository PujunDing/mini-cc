"""
CLI entry point for repo-health — GitHub repository health monitor.

Usage:
    python cli.py owner/repo [owner/repo ...] [--json]

Examples:
    python cli.py torvalds/linux
    python cli.py python/cpython microsoft/vscode --json
"""

import argparse
import json
import sys

from api import get_repo_stats


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="repo-health",
        description="Check GitHub repository health (stars, forks, open issues).",
    )
    parser.add_argument(
        "repos",
        nargs="+",
        help="Repository in owner/repo format (e.g. torvalds/linux)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON instead of human-readable text.",
    )
    return parser.parse_args()


def resolve_repo(raw: str) -> tuple[str, str]:
    """Split 'owner/repo' into (owner, repo), raise on malformed input."""
    parts = raw.strip("/").split("/")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError(f"Invalid repo format: '{raw}'. Expected owner/repo.")
    return parts[0], parts[1]


def run() -> int:
    args = parse_args()
    results = {}

    for raw in args.repos:
        try:
            owner, repo = resolve_repo(raw)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

        try:
            stats = get_repo_stats(owner, repo)
            results[f"{owner}/{repo}"] = stats
        except RuntimeError as exc:
            print(f"Error fetching {owner}/{repo}: {exc}", file=sys.stderr)
            return 1

    if args.json:
        json.dump(results, sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        for name, stats in results.items():
            print(
                f"{name}: "
                f"{stats['stars']} ★  "
                f"{stats['forks']} forks  "
                f"{stats['open_issues']} open issues"
            )

    return 0


if __name__ == "__main__":
    sys.exit(run())
