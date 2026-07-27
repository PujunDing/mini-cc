"""任务系统测试 —— create / list / claim / complete / 依赖。

用法:
    cd mini-cc/src
    python tests/test_task_system.py
"""

import os
import sys
import tempfile
from pathlib import Path

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core import task_system as ts


_tasks_dir = Path(tempfile.mkdtemp(prefix="mini-cc-tasks-"))


def teardown():
    import shutil
    shutil.rmtree(_tasks_dir, ignore_errors=True)


# ═══════════════════════════════════════════════════════════
#  create / load / list
# ═══════════════════════════════════════════════════════════

def test_create_task():
    t = ts.create_task("Test subject", _tasks_dir, description="desc")
    assert t.subject == "Test subject"
    assert t.status == "pending"
    assert t.owner is None
    assert (_tasks_dir / f"{t.id}.json").exists()


def test_list_tasks():
    ts.create_task("Task A", _tasks_dir)
    ts.create_task("Task B", _tasks_dir)
    tasks = ts.list_tasks(_tasks_dir)
    assert len(tasks) >= 2


def test_load_task():
    t = ts.create_task("Load me", _tasks_dir)
    loaded = ts.load_task(t.id, _tasks_dir)
    assert loaded.subject == "Load me"


# ═══════════════════════════════════════════════════════════
#  claim / complete
# ═══════════════════════════════════════════════════════════

def test_claim_and_complete():
    t = ts.create_task("Work item", _tasks_dir)
    result = ts.claim_task(t.id, _tasks_dir)
    assert "Claimed" in result
    updated = ts.load_task(t.id, _tasks_dir)
    assert updated.status == "in_progress"
    assert updated.owner == "agent"

    result = ts.complete_task(t.id, _tasks_dir)
    updated = ts.load_task(t.id, _tasks_dir)
    assert updated.status == "completed"


def test_claim_non_pending():
    t = ts.create_task("Already done", _tasks_dir)
    ts.claim_task(t.id, _tasks_dir)
    ts.complete_task(t.id, _tasks_dir)
    result = ts.claim_task(t.id, _tasks_dir)  # already completed
    assert "cannot claim" in result.lower()


# ═══════════════════════════════════════════════════════════
#  依赖
# ═══════════════════════════════════════════════════════════

def test_blocked_by():
    dep = ts.create_task("Dependency", _tasks_dir)
    child = ts.create_task("Child", _tasks_dir, blockedBy=[dep.id])
    # 依赖未完成 → 无法 claim
    assert ts.can_start(child.id, _tasks_dir) is False
    result = ts.claim_task(child.id, _tasks_dir)
    assert "Blocked" in result

    # 完成依赖 → 可以 claim
    ts.claim_task(dep.id, _tasks_dir)
    ts.complete_task(dep.id, _tasks_dir)
    assert ts.can_start(child.id, _tasks_dir) is True


def test_complete_unblocks():
    dep = ts.create_task("Dep", _tasks_dir)
    child = ts.create_task("Child", _tasks_dir, blockedBy=[dep.id])
    ts.claim_task(dep.id, _tasks_dir)
    result = ts.complete_task(dep.id, _tasks_dir)
    assert "Unblocked" in result


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("create task",              test_create_task),
        ("list tasks",               test_list_tasks),
        ("load task",                test_load_task),
        ("claim and complete",       test_claim_and_complete),
        ("claim non-pending",        test_claim_non_pending),
        ("blocked by dependency",    test_blocked_by),
        ("complete unblocks",        test_complete_unblocks),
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

    teardown()
    print(f"\n{passed} passed, {failed} failed, {len(tests)} total")
    if failed > 0:
        sys.exit(1)
