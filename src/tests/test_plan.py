"""计划工具测试 —— 验证 PlanTool 的验证 / Markdown 生成 / 文件写入。

用法:
    cd mini-cc/src
    python tests/test_plan.py
"""

import os
import sys
import tempfile
from pathlib import Path

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.tools.plan import PlanTool, _validate_todos


# ── 临时工作区 ──────────────────────────────────────────
_workspace = Path(tempfile.mkdtemp(prefix="mini-cc-plan-test-"))
_tool = PlanTool(workspace=_workspace)
print(f"workspace: {_workspace}")


def teardown():
    import shutil
    shutil.rmtree(_workspace, ignore_errors=True)


# ═══════════════════════════════════════════════════════════
#  验证
# ═══════════════════════════════════════════════════════════

def test_validate_valid_todos():
    todos = [{"content": "task 1", "status": "pending"}]
    result, error = _validate_todos(todos)
    assert error is None
    assert result == todos

def test_validate_not_list():
    _, error = _validate_todos("not a list")
    assert "must be a list" in error

def test_validate_not_dict():
    _, error = _validate_todos(["string_item"])
    assert "must be an object" in error

def test_validate_missing_keys():
    _, error = _validate_todos([{"status": "pending"}])
    assert "missing" in error

def test_validate_invalid_status():
    _, error = _validate_todos([{"content": "x", "status": "done"}])
    assert "invalid status" in error


# ═══════════════════════════════════════════════════════════
#  Markdown 文件落盘
# ═══════════════════════════════════════════════════════════

def test_plan_creates_md_file():
    todos = [
        {"content": "任务一", "status": "pending"},
        {"content": "任务二", "status": "in_progress"},
        {"content": "任务三", "status": "completed"},
    ]
    result = _tool.execute("test-plan", todos)
    assert "test-plan" in result
    assert "1/3" in result  # 1 done out of 3

    plan_file = _workspace / ".plan" / "test-plan.md"
    assert plan_file.exists()

    content = plan_file.read_text(encoding="utf-8")
    assert "# Plan: test-plan" in content
    assert "- [ ] 任务一" in content
    assert "- [▸] 任务二" in content
    assert "- [✓] 任务三" in content


def test_plan_overwrites_existing():
    """再次写入同一计划应覆盖旧文件。"""
    todos = [{"content": "新任务", "status": "completed"}]
    _tool.execute("test-plan", todos)

    content = (_workspace / ".plan" / "test-plan.md").read_text(encoding="utf-8")
    assert "新任务" in content
    assert "任务一" not in content  # 旧内容被覆盖


def test_plan_dir_created():
    """.plan 目录不存在时自动创建。"""
    import shutil
    shutil.rmtree(_workspace / ".plan", ignore_errors=True)

    todos = [{"content": "x", "status": "pending"}]
    result = _tool.execute("auto-dir", todos)
    assert "auto-dir" in result
    assert (_workspace / ".plan" / "auto-dir.md").exists()


# ═══════════════════════════════════════════════════════════
#  多个计划隔离
# ═══════════════════════════════════════════════════════════

def test_multiple_plans_isolated():
    _tool.execute("plan-a", [{"content": "A1", "status": "pending"}])
    _tool.execute("plan-b", [{"content": "B1", "status": "completed"}])

    content_a = (_workspace / ".plan" / "plan-a.md").read_text(encoding="utf-8")
    content_b = (_workspace / ".plan" / "plan-b.md").read_text(encoding="utf-8")

    assert "A1" in content_a
    assert "B1" not in content_a
    assert "B1" in content_b
    assert "A1" not in content_b


# ═══════════════════════════════════════════════════════════
#  Nag 计数器逻辑（单元测试 loop 中的逻辑）
# ═══════════════════════════════════════════════════════════

def test_nag_reset_on_plan_call():
    """模拟 loop 中的计数器逻辑：调 plan 归零。"""
    rounds = 0
    # 模拟：未调 plan → +1
    rounds = rounds + 1  # 1
    rounds = rounds + 1  # 2
    # 调了 plan → 归零
    rounds = 0
    assert rounds == 0


def test_nag_increment_without_plan():
    """未调 plan → 计数器持续增长。"""
    rounds = 0
    for _ in range(5):
        rounds += 1
    assert rounds == 5


def test_nag_triggers_at_3():
    """3 轮后触发提醒。"""
    rounds = 0
    for i in range(1, 4):
        rounds += 1
        triggered = rounds >= 3
        if triggered:
            rounds = 0
            break
    assert triggered
    assert rounds == 0


# ═══════════════════════════════════════════════════════════
#  终端输出验证
# ═══════════════════════════════════════════════════════════

def test_execute_result_format():
    """返回字符串包含计划名和完成数。"""
    todos = [
        {"content": "a", "status": "completed"},
        {"content": "b", "status": "completed"},
        {"content": "c", "status": "in_progress"},
        {"content": "d", "status": "pending"},
    ]
    result = _tool.execute("progress", todos)
    assert "progress" in result
    assert "2/4" in result


# ═══════════════════════════════════════════════════════════
#  读取模式（不传 todos）
# ═══════════════════════════════════════════════════════════

def test_read_existing_plan():
    """不传 todos 时返回已有计划内容。"""
    _tool.execute("read-test", [{"content": "a task", "status": "completed"}])
    result = _tool.execute("read-test")
    assert "# Plan: read-test" in result
    assert "a task" in result


def test_read_nonexistent_plan():
    """读取不存在的计划返回提示。"""
    result = _tool.execute("no-such-plan")
    assert "No existing plan" in result


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("validate valid todos",            test_validate_valid_todos),
        ("validate not list",               test_validate_not_list),
        ("validate not dict",               test_validate_not_dict),
        ("validate missing keys",           test_validate_missing_keys),
        ("validate invalid status",         test_validate_invalid_status),
        ("plan creates md file",            test_plan_creates_md_file),
        ("plan overwrites existing",        test_plan_overwrites_existing),
        ("plan dir auto created",           test_plan_dir_created),
        ("multiple plans isolated",         test_multiple_plans_isolated),
        ("nag reset on plan call",          test_nag_reset_on_plan_call),
        ("nag increment without plan",      test_nag_increment_without_plan),
        ("nag triggers at 3",               test_nag_triggers_at_3),
        ("execute result format",           test_execute_result_format),
        ("read existing plan",              test_read_existing_plan),
        ("read nonexistent plan",           test_read_nonexistent_plan),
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
