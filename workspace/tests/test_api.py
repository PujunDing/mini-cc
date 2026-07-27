"""Unit tests for gh_stats.api — uses mocked HTTP responses."""

import unittest
from unittest.mock import patch, MagicMock

from gh_stats.api import get_repo_stats, GitHubAPIError


class TestGetRepoStats(unittest.TestCase):
    """Tests for get_repo_stats with mocked requests.get."""

    @patch("gh_stats.api.requests.get")
    def test_successful_fetch(self, mock_get):
        """Test that a successful API response is parsed correctly."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "full_name": "octocat/Hello-World",
            "stargazers_count": 2500,
            "forks_count": 320,
            "open_issues_count": 5,
            "description": "My first repository on GitHub!",
            "language": "Python",
        }
        mock_get.return_value = mock_resp

        result = get_repo_stats("octocat", "Hello-World")
        self.assertEqual(result["full_name"], "octocat/Hello-World")
        self.assertEqual(result["stars"], 2500)
        self.assertEqual(result["forks"], 320)
        self.assertEqual(result["open_issues"], 5)
        self.assertEqual(result["description"], "My first repository on GitHub!")
        self.assertEqual(result["language"], "Python")

        mock_get.assert_called_once_with(
            "https://api.github.com/repos/octocat/Hello-World", timeout=10
        )

    @patch("gh_stats.api.requests.get")
    def test_repo_not_found(self, mock_get):
        """Test that a 404 response raises GitHubAPIError."""
        mock_resp = MagicMock()
        mock_resp.status_code = 404
        mock_resp.json.return_value = {"message": "Not Found"}
        mock_get.return_value = mock_resp

        with self.assertRaises(GitHubAPIError) as ctx:
            get_repo_stats("nonexistent", "repo")

        self.assertIn("Failed to fetch nonexistent/repo", str(ctx.exception))
        self.assertIn("404", str(ctx.exception))
        self.assertIn("Not Found", str(ctx.exception))

    @patch("gh_stats.api.requests.get")
    def test_rate_limit_exceeded(self, mock_get):
        """Test that a 403 rate-limit response raises GitHubAPIError."""
        mock_resp = MagicMock()
        mock_resp.status_code = 403
        mock_resp.json.return_value = {
            "message": "API rate limit exceeded for user."
        }
        mock_get.return_value = mock_resp

        with self.assertRaises(GitHubAPIError):
            get_repo_stats("popular", "repo")


if __name__ == "__main__":
    unittest.main()
