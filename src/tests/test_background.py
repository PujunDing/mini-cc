"""后台执行测试 —— is_slow / dispatch / collect。

用法:
    cd mini-cc/src
    python tests/test_background.py
"""

import os
import sys
import time

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core.background import BackgroundRunner


# ═══════════════════════════════════════════════════════════
#  is_slow
# ═══════════════════════════════════════════════════════════

def test_is_slow_install():
    r = BackgroundRunner()
    assert r.is_slow("bash", {"command": "pip install flask"}) is True


def test_is_slow_build():
    r = BackgroundRunner()
    assert r.is_slow("bash", {"command": "npm run build"}) is True


def test_is_slow_test():
    r = BackgroundRunner()
    assert r.is_slow("bash", {"command": "pytest tests/"}) is True


def test_is_slow_explicit_flag():
    r = BackgroundRunner()
    assert r.is_slow("bash", {"command": "echo hi", "run_in_background": True}) is True


def test_is_slow_quick_command():
    r = BackgroundRunner()
    assert r.is_slow("bash", {"command": "echo hello"}) is False


def test_is_slow_non_bash():
    r = BackgroundRunner()
    assert r.is_slow("read_file", {"path": "test.txt"}) is False


# ═══════════════════════════════════════════════════════════
#  dispatch + collect
# ═══════════════════════════════════════════════════════════

def test_dispatch_and_collect():
    r = BackgroundRunner()

    def fake_exec(name, inp):
        return f"output from {inp.get('command', '?')}"

    bg_id = r.dispatch("bash", {"command": "echo test", "_tool_use_id": "t1"}, fake_exec)
    assert bg_id.startswith("bg_")

    # 等待线程完成
    time.sleep(0.3)

    notifications = r.collect()
    assert len(notifications) == 1
    assert "<task_notification>" in notifications[0]
    assert "echo test" in notifications[0]


def test_custom_slow_keywords():
    r = BackgroundRunner(slow_keywords=["deploy-prod"])
    assert r.is_slow("bash", {"command": "deploy-prod --force"}) is True
    assert r.is_slow("bash", {"command": "pip install flask"}) is False


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("is_slow install",              test_is_slow_install),
        ("is_slow build",                test_is_slow_build),
        ("is_slow test",                 test_is_slow_test),
        ("is_slow explicit flag",        test_is_slow_explicit_flag),
        ("is_slow quick command",        test_is_slow_quick_command),
        ("is_slow non-bash",             test_is_slow_non_bash),
        ("dispatch and collect",         test_dispatch_and_collect),
        ("custom slow keywords",         test_custom_slow_keywords),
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
