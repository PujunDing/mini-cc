#!/usr/bin/env python3
"""Health check script that appends a timestamp and OK to health.log every 30 seconds."""

import time
import datetime


LOG_FILE = "health.log"


def write_health():
    """Append a timestamped OK line to health.log."""
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{now}] OK\n")
    print(f"[{now}] OK  -> {LOG_FILE}")


def main():
    print("Health check running, appending to health.log every 30s...")
    print("Press Ctrl+C to stop.")
    try:
        while True:
            write_health()
            time.sleep(30)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
