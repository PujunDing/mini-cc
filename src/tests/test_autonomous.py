"""自主 Agent 测试 —— idle_poll / scan_unclaimed / WORK/IDLE / owner check。

用法:
    cd mini-cc/src
    python tests/test_autonomous.py
"""

import os
import sys
import tempfile
from pathlib import Path

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core import task_system as ts
from agent_loop.tools.team_tools import _scan_unclaimed


def _td():
    return Path(tempfile.mkdtemp())


# ═══════════════════════════════════════════════════════════
#  _scan_unclaimed
# ═══════════════════════════════════════════════════════════

def test_scan_empty():
    assert _scan_unclaimed(_td()) == []

def test_scan_finds_pending():
    d = _td()
    t = ts.create_task("Work", d)
    found = _scan_unclaimed(d)
    assert len(found) == 1
    assert found[0]["id"] == t.id

def test_scan_skips_claimed():
    d = _td()
    t = ts.create_task("Taken", d)
    ts.claim_task(t.id, d, owner="researcher")
    assert _scan_unclaimed(d) == []

def test_scan_skips_completed():
    d = _td()
    t = ts.create_task("Done", d)
    ts.claim_task(t.id, d)
    ts.complete_task(t.id, d)
    assert _scan_unclaimed(d) == []

def test_scan_skips_blocked():
    d = _td()
    dep = ts.create_task("Dep", d)
    child = ts.create_task("Child", d, blockedBy=[dep.id])
    found = _scan_unclaimed(d)
    ids = [t["id"] for t in found]
    assert dep.id in ids
    assert child.id not in ids


# ═══════════════════════════════════════════════════════════
#  claim_task owner check
# ═══════════════════════════════════════════════════════════

def test_claim_already_owned():
    d = _td()
    t = ts.create_task("Mine", d)
    ts.claim_task(t.id, d, owner="researcher")
    result = ts.claim_task(t.id, d, owner="other_agent")
    assert "cannot claim" in result.lower()

def test_claim_owner_check_passed():
    d = _td()
    t = ts.create_task("Free", d)
    result = ts.claim_task(t.id, d, owner="anyone")
    assert "Claimed" in result


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("scan empty",                 test_scan_empty),
        ("scan finds pending",         test_scan_finds_pending),
        ("scan skips claimed",         test_scan_skips_claimed),
        ("scan skips completed",       test_scan_skips_completed),
        ("scan skips blocked",         test_scan_skips_blocked),
        ("claim already owned",        test_claim_already_owned),
        ("claim owner check passed",   test_claim_owner_check_passed),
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
