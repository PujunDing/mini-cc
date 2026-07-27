"""Cron 调度器测试 —— 表达式匹配 / 验证 / 调度 / 取消 / 队列。

用法:
    cd mini-cc/src
    python tests/test_cron.py
"""

import os
import sys
import time
from datetime import datetime
from pathlib import Path

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core import cron


# ═══════════════════════════════════════════════════════════
#  cron_matches
# ═══════════════════════════════════════════════════════════

def test_star_matches_all():
    assert cron.cron_matches("* * * * *", datetime(2026, 1, 1, 12, 30)) is True


def test_exact_minute_match():
    assert cron.cron_matches("30 12 1 1 *", datetime(2026, 1, 1, 12, 30)) is True


def test_exact_minute_no_match():
    assert cron.cron_matches("30 12 1 1 *", datetime(2026, 1, 1, 12, 31)) is False


def test_step_every_5():
    assert cron.cron_matches("*/5 * * * *", datetime(2026, 1, 1, 12, 0)) is True
    assert cron.cron_matches("*/5 * * * *", datetime(2026, 1, 1, 12, 5)) is True
    assert cron.cron_matches("*/5 * * * *", datetime(2026, 1, 1, 12, 3)) is False


def test_comma_list():
    assert cron.cron_matches("0,30 * * * *", datetime(2026, 1, 1, 12, 0)) is True
    assert cron.cron_matches("0,30 * * * *", datetime(2026, 1, 1, 12, 30)) is True
    assert cron.cron_matches("0,30 * * * *", datetime(2026, 1, 1, 12, 15)) is False


def test_range():
    assert cron.cron_matches("10-20 * * * *", datetime(2026, 1, 1, 12, 15)) is True
    assert cron.cron_matches("10-20 * * * *", datetime(2026, 1, 1, 12, 5)) is False


def test_dow():
    # 2026-01-05 is Monday (Python weekday=0, cron dow=1)
    mon = datetime(2026, 1, 5, 9, 0)
    assert cron.cron_matches("0 9 * * 1", mon) is True
    assert cron.cron_matches("0 9 * * 2", mon) is False


# ═══════════════════════════════════════════════════════════
#  validate_cron
# ═══════════════════════════════════════════════════════════

def test_validate_valid():
    assert cron.validate_cron("*/5 * * * *") is None
    assert cron.validate_cron("0 9 * * 1-5") is None


def test_validate_invalid_field_count():
    assert cron.validate_cron("* * * *") is not None
    assert cron.validate_cron("* * * * * *") is not None


def test_validate_out_of_bounds():
    assert cron.validate_cron("60 * * * *") is not None
    assert cron.validate_cron("* 25 * * *") is not None


# ═══════════════════════════════════════════════════════════
#  schedule / cancel / list
# ═══════════════════════════════════════════════════════════

def test_schedule_and_list():
    result = cron.schedule_job("0 9 * * *", "daily check", durable=False)
    assert isinstance(result, cron.CronJob)
    jobs = cron.list_jobs()
    assert any(j.id == result.id for j in jobs)


def test_schedule_invalid_cron():
    result = cron.schedule_job("bad cron", "test")
    assert isinstance(result, str)


def test_cancel_job():
    job = cron.schedule_job("0 9 * * *", "to cancel", durable=False)
    assert isinstance(job, cron.CronJob)
    result = cron.cancel_job(job.id)
    assert "Cancelled" in result
    assert cron.cancel_job(job.id) == f"Job {job.id} not found"


# ═══════════════════════════════════════════════════════════
#  queue
# ═══════════════════════════════════════════════════════════

def test_consume_empty_queue():
    fired = cron.consume_cron_queue()
    assert fired == []


def test_has_cron_queue_empty():
    assert cron.has_cron_queue() is False


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("star matches all",           test_star_matches_all),
        ("exact minute match",         test_exact_minute_match),
        ("exact minute no match",      test_exact_minute_no_match),
        ("step every 5",               test_step_every_5),
        ("comma list",                 test_comma_list),
        ("range",                      test_range),
        ("day of week",                test_dow),
        ("validate valid",             test_validate_valid),
        ("validate bad field count",   test_validate_invalid_field_count),
        ("validate out of bounds",     test_validate_out_of_bounds),
        ("schedule and list",          test_schedule_and_list),
        ("schedule invalid cron",      test_schedule_invalid_cron),
        ("cancel job",                 test_cancel_job),
        ("consume empty queue",        test_consume_empty_queue),
        ("has cron queue empty",       test_has_cron_queue_empty),
    ]

    passed = 0
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"  PASS  {name}")
            passed += 1
        except AssertionError as e:
            print(f"  FAIL  {name}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ERROR {name}: {type(e).__name__}: {e}")
            failed += 1

    print(f"\n{passed} passed, {failed} failed, {len(tests)} total")
    if failed > 0:
        sys.exit(1)
