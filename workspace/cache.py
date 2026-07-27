"""SQLite cache layer with per-key TTL (default 5 minutes)."""

import sqlite3
import time
import json
from typing import Any, Optional

DB_PATH = "weather_cache.db"
DEFAULT_TTL = 300  # 5 minutes in seconds


def _conn() -> sqlite3.Connection:
    """Get a connection and ensure the cache table exists."""
    c = sqlite3.connect(DB_PATH)
    c.execute(
        "CREATE TABLE IF NOT EXISTS cache ("
        "  key TEXT PRIMARY KEY,"
        "  data TEXT NOT NULL,"
        "  created_at REAL NOT NULL"
        ")"
    )
    c.commit()
    return c


def get(key: str, ttl: int = DEFAULT_TTL) -> Optional[Any]:
    """Return cached data if not expired, else None."""
    c = _conn()
    row = c.execute(
        "SELECT data, created_at FROM cache WHERE key = ?", (key,)
    ).fetchone()
    c.close()

    if row is None:
        return None

    data_str, created_at = row
    age = time.time() - created_at
    if age > ttl:
        return None  # expired

    return json.loads(data_str)


def set(key: str, data: Any) -> None:
    """Store data in cache with current timestamp."""
    c = _conn()
    c.execute(
        "INSERT OR REPLACE INTO cache (key, data, created_at) VALUES (?, ?, ?)",
        (key, json.dumps(data), time.time()),
    )
    c.commit()
    c.close()
