"""
Tests for repo-health — api.py (get_repo_stats) and cli.py (resolve_repo).
"""

import json
import sys
import unittest
import urllib.error
from unittest.mock import patch, MagicMock

import api
import cli


class TestGetRepoStats(unittest.TestCase):
    """Test the GitHub API client with mocked HTTP responses."""

    @patch("api.urllib.request.urlopen")
    def test_returns_expected_fields(self, mock_urlopen):
        """A successful API call returns the three expected keys."""
        cm = MagicMock()
        cm.__enter__.return_value = cm
        cm.headers = {"X-RateLimit-Remaining": "59"}
        cm.read.return_value = json.dumps({
            "stargazers_count": 12345,
            "forks_count": 678,
            "open_issues_count": 42,
        }).encode("utf-8")
        mock_urlopen.return_value = cm

        result = api.get_repo_stats("testowner", "testrepo")
        self.assertEqual(result, {"stars": 12345, "forks": 678, "open_issues": 42})
        self.assertIsInstance(result["stars"], int)
        self.assertIsInstance(result["forks"], int)
        self.assertIsInstance(result["open_issues"], int)

    @patch("api.urllib.request.urlopen")
    def test_http_error_404_raises_runtime_error(self, mock_urlopen):
        """A 404 error raises RuntimeError with descriptive message."""
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="https://api.github.com/repos/ghost/notfound",
            code=404,
            msg="Not Found",
            hdrs=MagicMock(),
            fp=None,
        )

        with self.assertRaises(RuntimeError) as ctx:
            api.get_repo_stats("ghost", "notfound")
        self.assertIn("404", str(ctx.exception))

    @patch("api.urllib.request.urlopen")
    def test_rate_limit_raises_runtime_error(self, mock_urlopen):
        """Rate-limit exhaustion (403 + X-RateLimit-Remaining: 0) raises."""
        hdrs = MagicMock()
        hdrs.get.return_value = "0"  # X-RateLimit-Remaining
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="https://api.github.com/repos/a/b",
            code=403,
            msg="Forbidden",
            hdrs=hdrs,
            fp=None,
        )

        with self.assertRaises(RuntimeError) as ctx:
            api.get_repo_stats("a", "b")
        self.assertIn("rate limit", str(ctx.exception))

    @patch("api.urllib.request.urlopen")
    def test_missing_fields_default_to_zero(self, mock_urlopen):
        """Missing keys in JSON default to 0."""
        cm = MagicMock()
        cm.__enter__.return_value = cm
        cm.headers = {}
        cm.read.return_value = b"{}"
        mock_urlopen.return_value = cm

        result = api.get_repo_stats("x", "y")
        self.assertEqual(result, {"stars": 0, "forks": 0, "open_issues": 0})


class TestResolveRepo(unittest.TestCase):
    """Test CLI argument parsing helpers."""

    def test_resolve_valid(self):
        self.assertEqual(cli.resolve_repo("a/b"), ("a", "b"))

    def test_resolve_trailing_slash(self):
        self.assertEqual(cli.resolve_repo("a/b/"), ("a", "b"))

    def test_resolve_invalid(self):
        with self.assertRaises(ValueError):
            cli.resolve_repo("no-slash")

    def test_resolve_too_many_parts(self):
        with self.assertRaises(ValueError):
            cli.resolve_repo("a/b/c")


if __name__ == "__main__":
    unittest.main()
