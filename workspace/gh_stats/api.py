"""GitHub REST API client for fetching repository stats."""

import requests

BASE_URL = "https://api.github.com"


class GitHubAPIError(Exception):
    """Raised when the GitHub API returns an error."""

    pass


def get_repo_stats(owner: str, repo: str) -> dict:
    """Fetch star, fork, and open_issues counts for a GitHub repository.

    Args:
        owner: Repository owner (username or organization).
        repo: Repository name.

    Returns:
        A dictionary with keys: full_name, stars, forks, open_issues, description, language.

    Raises:
        GitHubAPIError: If the API request fails or returns a non-200 status.
    """
    url = f"{BASE_URL}/repos/{owner}/{repo}"
    resp = requests.get(url, timeout=10)

    if resp.status_code != 200:
        raise GitHubAPIError(
            f"Failed to fetch {owner}/{repo}: HTTP {resp.status_code} — "
            f"{resp.json().get('message', 'Unknown error')}"
        )

    data = resp.json()
    return {
        "full_name": data["full_name"],
        "stars": data["stargazers_count"],
        "forks": data["forks_count"],
        "open_issues": data["open_issues_count"],
        "description": data.get("description", ""),
        "language": data.get("language", ""),
    }
