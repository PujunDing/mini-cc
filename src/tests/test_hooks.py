"""Hook 系统测试 —— 覆盖注册 / 触发 / 拦截 / 短路。

用法:
    cd mini-cc/src
    python tests/test_hooks.py
"""

import os
import sys

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.hooks.manager import HOOKS, register_hook, trigger_hooks


def _clear_hooks():
    """清空所有 hook（测试间隔离）。"""
    for event in list(HOOKS.keys()):
        HOOKS[event].clear()


# ═══════════════════════════════════════════════════════════
#  基础机制
# ═══════════════════════════════════════════════════════════

def test_register_and_trigger():
    _clear_hooks()
    calls = []
    register_hook("PreToolUse", lambda name, args: calls.append((name, args)) or None)
    result = trigger_hooks("PreToolUse", "bash", {"command": "ls"})
    assert result is None
    assert calls == [("bash", {"command": "ls"})]


def test_multiple_hooks_same_event():
    _clear_hooks()
    order = []
    register_hook("PreToolUse", lambda *a: order.append(1) or None)
    register_hook("PreToolUse", lambda *a: order.append(2) or None)
    trigger_hooks("PreToolUse", "x", {})
    assert order == [1, 2]


def test_interception_stops_subsequent():
    """第一个返回非 None 的 hook 拦截，后续不执行。"""
    _clear_hooks()
    order = []
    register_hook("PreToolUse", lambda *a: order.append("blocked") or "denied")
    register_hook("PreToolUse", lambda *a: order.append("never_called") or None)
    result = trigger_hooks("PreToolUse", "write_file", {})
    assert result == "denied"
    assert order == ["blocked"]  # 第二个没执行


def test_empty_event_no_crash():
    _clear_hooks()
    result = trigger_hooks("Stop", [])
    assert result is None


def test_hook_returns_none_passes_through():
    _clear_hooks()
    register_hook("PostToolUse", lambda *a: None)
    result = trigger_hooks("PostToolUse", "bash", {}, "output")
    assert result is None


# ═══════════════════════════════════════════════════════════
#  builtin hooks
# ═══════════════════════════════════════════════════════════

def test_log_hook_returns_none():
    from agent_loop.hooks.builtin import log_hook
    result = log_hook("bash", {"command": "echo hello"})
    assert result is None  # 纯日志，不拦截


def test_large_output_hook_triggers_on_big_output():
    from agent_loop.hooks.builtin import large_output_hook
    # > 100k → 应告警但不应拦截
    result = large_output_hook("bash", {}, "x" * 100001)
    assert result is None  # 告警但不拦截


def test_large_output_hook_silent_on_small_output():
    from agent_loop.hooks.builtin import large_output_hook
    result = large_output_hook("bash", {}, "short")
    assert result is None


def test_summary_hook_returns_none():
    from agent_loop.hooks.builtin import summary_hook
    result = summary_hook([
        {"role": "user", "content": "hi"},
        {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "1", "content": "ok"},
            {"type": "tool_result", "tool_use_id": "2", "content": "ok"},
        ]},
    ])
    assert result is None


# ═══════════════════════════════════════════════════════════
#  permission_hook
# ═══════════════════════════════════════════════════════════

def test_permission_hook_blocks_c_drive():
    from agent_loop.safety.permissions import permission_hook
    result = permission_hook("write_file", {"path": "C:\\Users\\test.txt"})
    assert result is not None
    assert "Permission denied" in result


def test_permission_hook_allows_allowed_path():
    from agent_loop.safety.permissions import permission_hook
    result = permission_hook("write_file", {"path": "D:\\learning\\file.txt"})
    assert result is None


def test_permission_hook_not_write_tool():
    from agent_loop.safety.permissions import permission_hook
    result = permission_hook("read_file", {"path": "C:\\secret.txt"})
    assert result is None  # read 不受限制


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("register and trigger",            test_register_and_trigger),
        ("multiple hooks same event",       test_multiple_hooks_same_event),
        ("interception stops subsequent",   test_interception_stops_subsequent),
        ("empty event no crash",            test_empty_event_no_crash),
        ("None passes through",             test_hook_returns_none_passes_through),
        ("log hook returns None",           test_log_hook_returns_none),
        ("large output hook triggers",      test_large_output_hook_triggers_on_big_output),
        ("large output hook silent",        test_large_output_hook_silent_on_small_output),
        ("summary hook returns None",       test_summary_hook_returns_none),
        ("permission blocks C drive",       test_permission_hook_blocks_c_drive),
        ("permission allows allowed path",  test_permission_hook_allows_allowed_path),
        ("permission ignores read_file",    test_permission_hook_not_write_tool),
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
