"""Worktree 测试 —— 名称校验 / 创建 / 删除 / 保留。

用法:
    cd mini-cc/src
    python tests/test_worktree.py
"""

import os
import sys
import tempfile
from pathlib import Path

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core import worktree as wt
from agent_loop.core.task_system import Task, bind_task_to_worktree, create_task


_tmp = Path(tempfile.mkdtemp(prefix="mini-cc-wt-"))
_wtdir = _tmp / ".worktrees"
_wtdir.mkdir()


def _init_git():
    import subprocess
    subprocess.run(["git", "init"], cwd=_tmp, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"],
                   cwd=_tmp, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"],
                   cwd=_tmp, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "init"],
                   cwd=_tmp, capture_output=True)


def teardown():
    import shutil
    shutil.rmtree(_tmp, ignore_errors=True)


# ═══════════════════════════════════════════════════════════
#  validate
# ═══════════════════════════════════════════════════════════

def test_valid_names():
    assert wt.validate_worktree_name("auth") is None
    assert wt.validate_worktree_name("feature-42") is None
    assert wt.validate_worktree_name("bug.fix_v2") is None

def test_invalid_names():
    assert wt.validate_worktree_name("") is not None
    assert wt.validate_worktree_name("..") is not None
    assert wt.validate_worktree_name("a/b") is not None
    assert wt.validate_worktree_name("a" * 65) is not None


# ═══════════════════════════════════════════════════════════
#  create / remove / keep
# ═══════════════════════════════════════════════════════════

def test_create_no_git():
    d = Path(tempfile.mkdtemp())
    wd = d / ".worktrees"; wd.mkdir()
    result = wt.create_worktree("test", d, wd)
    assert "not a git repo" in result.lower()
    tdir = d / ".tasks"; tdir.mkdir()

def test_create_with_git():
    _init_git()
    result = wt.create_worktree("auth", _tmp, _wtdir)
    assert "created" in result.lower()
    assert (_wtdir / "auth").exists()

def test_create_duplicate():
    result = wt.create_worktree("auth", _tmp, _wtdir)
    assert "already exists" in result.lower()

def test_remove_with_changes():
    (_wtdir / "auth" / "test.txt").write_text("hello")
    result = wt.remove_worktree("auth", _tmp, _wtdir)
    assert "uncommitted" in result.lower()

def test_remove_discard_changes():
    result = wt.remove_worktree("auth", _tmp, _wtdir, discard_changes=True)
    assert "removed" in result.lower()
    assert not (_wtdir / "auth").exists()

def test_remove_nonexistent():
    result = wt.remove_worktree("none", _tmp, _wtdir)
    assert "not found" in result.lower()


# ═══════════════════════════════════════════════════════════
#  task binding
# ═══════════════════════════════════════════════════════════

def test_bind_task_to_worktree():
    tdir = _tmp / ".tasks"; tdir.mkdir(exist_ok=True)
    task = create_task("Bind test", tdir)
    result = bind_task_to_worktree(task.id, tdir, "auth")
    assert "Bound" in result


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("valid names",           test_valid_names),
        ("invalid names",         test_invalid_names),
        ("create no git",         test_create_no_git),
        ("create with git",       test_create_with_git),
        ("create duplicate",      test_create_duplicate),
        ("remove with changes",   test_remove_with_changes),
        ("remove discard",        test_remove_discard_changes),
        ("remove nonexistent",    test_remove_nonexistent),
        ("bind task",             test_bind_task_to_worktree),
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
