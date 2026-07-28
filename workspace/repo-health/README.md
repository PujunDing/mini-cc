# repo-health

Analyze GitHub repository health metrics.

## Features

- Fetch star count, fork count, and open issues from the GitHub REST API.
- Plot repository statistics with matplotlib.
- Pure Python stdlib for API calls — no third-party dependencies for core functionality.

## Files

| File | Purpose |
|------|---------|
| `api.py` / `gh_stats/api.py` | GitHub API client — `get_repo_stats(owner, repo)` |
| `gh_stats/plot.py` | Matplotlib bar chart of repo metrics |
| `tests/` | Unit tests |

## Usage

### API Client

```bash
# Human-readable output
python api.py torvalds linux

# JSON output
python api.py torvalds linux --json
```

```python
from api import get_repo_stats

stats = get_repo_stats("torvalds", "linux")
print(stats)
# {"stars": 185000, "forks": 55000, "open_issues": 1200}
```

### Error Handling

All errors are raised as `RuntimeError`:

- **HTTP 404**: Repository not found
- **Rate limit**: 403 with `X-RateLimit-Remaining: 0`
- **Network errors**: Connection failures
- **JSON errors**: Malformed responses

## Requirements

- Python 3.8+
- `matplotlib` (for plotting only; optional)

## License

MIT
