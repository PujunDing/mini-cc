"""
GitHub REST API client for repository statistics.

Uses only the standard library (urllib.request + json).
Retrieves star count, fork count, and open issues count
from GET /repos/{owner}/{repo} — no authentication required.
"""

import json
import urllib.request
import urllib.error

BASE_URL = "https://api.github.com"
USER_AGENT = "repo-health/1.0"


def get_repo_stats(owner: str, repo: str) -> dict:
    """Fetch star, fork, and open-issue counts for a GitHub repository.

    Args:
        owner: The GitHub username or organization name.
        repo:  The repository name.

    Returns:
        A dict with keys:
            "stars"       (int)  – stargazers_count
            "forks"       (int)  – forks_count
            "open_issues" (int)  – open_issues_count

    Raises:
        RuntimeError: On HTTP errors (4xx, 5xx), rate-limit exhaustion,
                      JSON decode failures, or network issues.
    """
    url = f"{BASE_URL}/repos/{owner}/{repo}"

    req = urllib.request.Request(url)
    req.add_header("User-Agent", USER_AGENT)
    req.add_header("Accept", "application/vnd.github.v3+json")

    try:
        with urllib.request.urlopen(req) as resp:
            remaining = resp.headers.get("X-RateLimit-Remaining")
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        remaining = exc.headers.get("X-RateLimit-Remaining") if exc.headers else None
        if exc.code == 403 and remaining == "0":
            raise RuntimeError(
                f"rate limit exceeded: {exc.code} {exc.reason}"
            ) from exc
        details = ""
        try:
            err_body = exc.read().decode("utf-8")
            err_json = json.loads(err_body)
            details = err_json.get("message", "")
        except Exception:
            pass
        msg = f"HTTP {exc.code} {exc.reason}"
        if details:
            msg += f" — {details}"
        raise RuntimeError(msg) from exc

    except urllib.error.URLError as exc:
        raise RuntimeError(f"network or URL error: {exc.reason}") from exc

    try:
        data = json.loads(body)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"failed to parse JSON response: {exc}") from exc

    return {
        "stars": data.get("stargazers_count", 0),
        "forks": data.get("forks_count", 0),
        "open_issues": data.get("open_issues_count", 0),
    }
