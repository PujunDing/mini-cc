"""CLI entry point for gh-stats: GitHub star trend analysis tool."""

import argparse
import sys

from gh_stats.api import get_repo_stats, GitHubAPIError


def _parse_repo(arg: str):
    """Parse 'owner/repo' string into (owner, repo)."""
    if "/" not in arg:
        raise argparse.ArgumentTypeError(
            f"Invalid repo format '{arg}'. Expected: owner/repo"
        )
    owner, repo = arg.split("/", 1)
    return owner, repo


def cmd_repo(args):
    """Handle 'repo' subcommand — print stats for a single repository."""
    owner, repo = _parse_repo(args.repo)
    try:
        stats = get_repo_stats(owner, repo)
    except GitHubAPIError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"{'='*50}")
    print(f"  📦  {stats['full_name']}")
    print(f"{'='*50}")
    print(f"  ⭐ Stars:        {stats['stars']:,}")
    print(f"  🍴 Forks:        {stats['forks']:,}")
    print(f"  🐛 Open Issues:  {stats['open_issues']:,}")
    if stats["description"]:
        print(f"  📝 Description:  {stats['description']}")
    if stats["language"]:
        print(f"  🔤 Language:     {stats['language']}")
    print(f"{'='*50}")


def cmd_compare(args):
    """Handle 'compare' subcommand — compare two repositories side by side."""
    repos = []
    for arg in [args.repo1, args.repo2]:
        owner, repo = _parse_repo(arg)
        try:
            repos.append(get_repo_stats(owner, repo))
        except GitHubAPIError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)

    r1, r2 = repos

    col_width = 26
    header = f"  {'Metric':<22} | {'  ' + r1['full_name']:<{col_width}} | {'  ' + r2['full_name']}"
    print("=" * len(header))
    print(header)
    print("=" * len(header))

    metrics = [
        ("⭐ Stars", "stars"),
        ("🍴 Forks", "forks"),
        ("🐛 Open Issues", "open_issues"),
        ("🔤 Language", "language"),
    ]

    for label, key in metrics:
        v1 = str(r1[key]) if r1[key] else "—"
        v2 = str(r2[key]) if r2[key] else "—"
        if isinstance(r1[key], int):
            v1 = f"{r1[key]:,}"
            v2 = f"{r2[key]:,}"
        print(f"  {label:<22} | {v1:>{col_width - 2}} | {v2:>{col_width - 2}}")

    print("=" * len(header))

    # Highlight differences
    if r1["stars"] > r2["stars"]:
        print(f"  🏆 {r1['full_name']} leads in stars by {r1['stars'] - r2['stars']:,}")
    elif r2["stars"] > r1["stars"]:
        print(f"  🏆 {r2['full_name']} leads in stars by {r2['stars'] - r1['stars']:,}")
    else:
        print("  🤝 Both repos have the same star count!")


def main():
    parser = argparse.ArgumentParser(
        prog="gh-stats",
        description="GitHub repository star-trend analysis tool",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # repo <owner/repo>
    p_repo = sub.add_parser("repo", help="Show stats for a single repository")
    p_repo.add_argument("repo", help="Repository in owner/repo format")

    # compare <repo1> <repo2>
    p_comp = sub.add_parser("compare", help="Compare two repositories side by side")
    p_comp.add_argument("repo1", help="First repository (owner/repo)")
    p_comp.add_argument("repo2", help="Second repository (owner/repo)")

    args = parser.parse_args()

    if args.command == "repo":
        cmd_repo(args)
    elif args.command == "compare":
        cmd_compare(args)


if __name__ == "__main__":
    main()
