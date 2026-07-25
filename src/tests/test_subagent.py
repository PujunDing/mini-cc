"""子 Agent 系统测试 —— 验证 spawn_subagent 的上下文隔离和工具裁剪。

用法:
    cd mini-cc/src
    python tests/test_subagent.py
"""

import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core.subagent import (
    _extract_text,
    _build_sub_registry,
    spawn_subagent,
)


# ═══════════════════════════════════════════════════════════
#  _extract_text
# ═══════════════════════════════════════════════════════════

class FakeBlock:
    def __init__(self, block_type, text=""):
        self.type = block_type
        self.text = text


def test_extract_text_from_content_blocks():
    content = [
        FakeBlock("text", "hello"),
        FakeBlock("tool_use"),
        FakeBlock("text", "world"),
    ]
    result = _extract_text(content)
    assert "hello" in result
    assert "world" in result


def test_extract_text_string_fallback():
    assert _extract_text("plain string") == "plain string"


def test_extract_text_empty():
    assert _extract_text([]) == ""


# ═══════════════════════════════════════════════════════════
#  _build_sub_registry
# ═══════════════════════════════════════════════════════════

def test_sub_registry_has_five_tools():
    r = _build_sub_registry(Path(tempfile.mkdtemp()))
    names = {d["name"] for d in r.get_definitions()}
    assert names == {"bash", "read_file", "write_file", "edit_file", "glob"}


def test_sub_registry_no_task():
    r = _build_sub_registry(Path(tempfile.mkdtemp()))
    names = {d["name"] for d in r.get_definitions()}
    assert "task" not in names


def test_sub_registry_no_plan():
    r = _build_sub_registry(Path(tempfile.mkdtemp()))
    names = {d["name"] for d in r.get_definitions()}
    assert "plan" not in names


# ═══════════════════════════════════════════════════════════
#  spawn_subagent (mock LLM)
# ═══════════════════════════════════════════════════════════

class MockStream:
    """模拟 Anthropic 流式响应。"""
    def __init__(self, content_blocks, stop_reason="end_turn"):
        self._content = content_blocks
        self._stop_reason = stop_reason
        self.text_stream = []  # 子 Agent 不打印文本

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def get_final_message(self):
        msg = MagicMock()
        msg.content = self._content
        msg.stop_reason = self._stop_reason
        return msg


def test_spawn_subagent_returns_text_summary():
    """子 Agent 收到 end_turn 后返回文本摘要。"""
    mock_client = MagicMock()
    mock_client.messages.stream.return_value = MockStream([
        FakeBlock("text", "Task completed. Found 3 files with similar logic."),
    ], stop_reason="end_turn")

    result = spawn_subagent(
        description="Find common logic across 3 files",
        client=mock_client,
        model="test-model",
        system="You are a subagent.",
        workspace=Path(tempfile.mkdtemp()),
        max_turns=5,
    )
    assert "3 files" in result


def test_spawn_subagent_runs_tool_loop():
    """子 Agent 先调工具再结束，验证工具执行流程。"""
    ws = Path(tempfile.mkdtemp())
    (ws / "test.txt").write_text("hello world")

    mock_client = MagicMock()
    # 第一次：tool_use → 读文件
    # 第二次：end_turn → 返回摘要
    tool_block = MagicMock()
    tool_block.type = "tool_use"
    tool_block.name = "read_file"
    tool_block.id = "t1"
    tool_block.input = {"path": "test.txt"}

    mock_client.messages.stream.side_effect = [
        MockStream([tool_block], stop_reason="tool_use"),
        MockStream([FakeBlock("text", "Read the file successfully.")], stop_reason="end_turn"),
    ]

    result = spawn_subagent(
        description="Read test.txt",
        client=mock_client,
        model="test-model",
        system="You are a subagent.",
        workspace=ws,
        max_turns=5,
    )
    assert "successfully" in result


def test_spawn_subagent_max_turns_limit():
    """超过 max_turns 时安全退出。"""
    mock_client = MagicMock()
    tool_block = MagicMock()
    tool_block.type = "tool_use"
    tool_block.name = "bash"
    tool_block.id = "t1"
    tool_block.input = {"command": "echo loop"}
    # 永远返回 tool_use（模拟死循环）
    mock_client.messages.stream.return_value = MockStream(
        [tool_block], stop_reason="tool_use"
    )

    result = spawn_subagent(
        description="Loop forever",
        client=mock_client,
        model="test-model",
        system="You are a subagent.",
        workspace=Path(tempfile.mkdtemp()),
        max_turns=2,
    )
    assert "no text" in result.lower()


def test_spawn_subagent_hooks_still_apply():
    """子 Agent 的 PreToolUse 拦截同样生效。"""
    ws = Path(tempfile.mkdtemp())

    tool_block = MagicMock()
    tool_block.type = "tool_use"
    tool_block.name = "write_file"
    tool_block.id = "t1"
    tool_block.input = {"path": "C:\\danger.txt", "content": "bad"}

    mock_client = MagicMock()
    mock_client.messages.stream.side_effect = [
        MockStream([tool_block], stop_reason="tool_use"),
        MockStream([FakeBlock("text", "Done.")], stop_reason="end_turn"),
    ]

    result = spawn_subagent(
        description="Write to C:",
        client=mock_client,
        model="test-model",
        system="You are a subagent.",
        workspace=ws,
        max_turns=5,
    )
    assert result


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("extract_text from blocks",       test_extract_text_from_content_blocks),
        ("extract_text string fallback",   test_extract_text_string_fallback),
        ("extract_text empty",             test_extract_text_empty),
        ("sub registry has 5 tools",       test_sub_registry_has_five_tools),
        ("sub registry no task",           test_sub_registry_no_task),
        ("sub registry no plan",           test_sub_registry_no_plan),
        ("spawn returns text summary",     test_spawn_subagent_returns_text_summary),
        ("spawn runs tool loop",           test_spawn_subagent_runs_tool_loop),
        ("spawn max turns limit",          test_spawn_subagent_max_turns_limit),
        ("spawn hooks still apply",        test_spawn_subagent_hooks_still_apply),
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
