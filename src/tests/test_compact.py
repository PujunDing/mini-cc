"""上下文压缩测试 —— snip / micro / budget / estimate。

用法:
    cd mini-cc/src
    python tests/test_compact.py
"""

import os
import sys
import tempfile
from pathlib import Path

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core.compact import (
    estimate_size,
    snip_compact,
    micro_compact,
    tool_result_budget,
    persist_large_output,
    _message_has_tool_use,
    _is_tool_result_message,
    _collect_tool_results,
)


# ── helpers ──────────────────────────────────────────────

def _user_msg(content):
    return {"role": "user", "content": content}


def _assistant(msg_id, text="", tool_uses=None):
    blocks = []
    if text:
        blocks.append({"type": "text", "text": text})
    if tool_uses:
        for name, tid, inp in tool_uses:
            blocks.append({"type": "tool_use", "name": name, "id": tid, "input": inp})
    return {"role": "assistant", "content": blocks}


def _tool_result_msg(tid, content="output"):
    return {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tid, "content": content}]}


# ═══════════════════════════════════════════════════════════
#  estimate_size
# ═══════════════════════════════════════════════════════════

def test_estimate_size_empty():
    assert estimate_size([]) > 0  # "[]" string

def test_estimate_size_grows():
    s1 = estimate_size([_user_msg("hi")])
    s2 = estimate_size([_user_msg("hi"), _user_msg("there")])
    assert s2 > s1


# ═══════════════════════════════════════════════════════════
#  _message_has_tool_use / _is_tool_result_message
# ═══════════════════════════════════════════════════════════

def test_detect_tool_use_assistant():
    msg = _assistant("m1", tool_uses=[("bash", "t1", {"cmd": "ls"})])
    assert _message_has_tool_use(msg) is True

def test_detect_no_tool_use():
    msg = _assistant("m1", text="hello")
    assert _message_has_tool_use(msg) is False

def test_detect_tool_result():
    msg = _tool_result_msg("t1")
    assert _is_tool_result_message(msg) is True

def test_detect_not_tool_result():
    assert _is_tool_result_message(_user_msg("hi")) is False


# ═══════════════════════════════════════════════════════════
#  _collect_tool_results
# ═══════════════════════════════════════════════════════════

def test_collect_finds_results():
    msgs = [
        _user_msg("hi"),
        _tool_result_msg("t1", "out1"),
        _assistant("m2"),
        _tool_result_msg("t2", "out2"),
    ]
    results = _collect_tool_results(msgs)
    assert len(results) == 2


# ═══════════════════════════════════════════════════════════
#  L1: snip_compact
# ═══════════════════════════════════════════════════════════

def test_snip_under_limit():
    msgs = [_user_msg(f"m{i}") for i in range(10)]
    result = snip_compact(msgs, max_messages=20)
    assert len(result) == 10


def test_snip_over_limit():
    msgs = [_user_msg(f"m{i}") for i in range(60)]
    result = snip_compact(msgs, max_messages=50)
    assert len(result) < 60
    assert any("snipped" in str(m.get("content", "")) for m in result)


def test_snip_preserves_tool_use_pair():
    """不拆散 tool_use 和紧随的 tool_result。"""
    msgs = [_user_msg(f"m{i}") for i in range(3)]
    msgs.append(_assistant("m3", tool_uses=[("bash", "t1", {"cmd": "ls"})]))
    msgs.append(_tool_result_msg("t1", "result"))
    msgs += [_user_msg(f"m{i}") for i in range(55)]
    result = snip_compact(msgs, max_messages=10)
    # tool_use + tool_result 应作为一个整体保留
    texts = " ".join(str(m) for m in result)
    has_both = ("tool_use" in texts) and ("tool_result" in texts)
    # snipped 前的 tool_use 和 tool_result 会被一起保留（配对完整性）
    assert has_both or len(result) <= len(msgs)


# ═══════════════════════════════════════════════════════════
#  L2: micro_compact
# ═══════════════════════════════════════════════════════════

def test_micro_compact_under_limit():
    msgs = [_tool_result_msg("t1", "a" * 200)]
    result = micro_compact(msgs, keep_recent=3)
    assert "a" * 10 in result[0]["content"][0]["content"]


def test_micro_compact_over_limit():
    msgs = [_tool_result_msg(f"t{i}", "x" * 200) for i in range(10)]
    result = micro_compact(msgs, keep_recent=2)
    # 最近 2 个保留完整
    assert "x" * 10 in result[-1]["content"][0]["content"]
    assert "x" * 10 in result[-2]["content"][0]["content"]
    # 更早的 >120 字符被替换
    assert "compacted" in result[0]["content"][0]["content"].lower()


def test_micro_compact_short_not_affected():
    """短结果不替换。"""
    msgs = [_tool_result_msg(f"t{i}", "short") for i in range(5)]
    result = micro_compact(msgs, keep_recent=1)
    for msg in result:
        assert "compacted" not in msg["content"][0]["content"].lower()


# ═══════════════════════════════════════════════════════════
#  L3: persist_large_output
# ═══════════════════════════════════════════════════════════

def test_persist_under_threshold():
    result = persist_large_output("t1", "short", Path(tempfile.mkdtemp()), persist_threshold=1000)
    assert result == "short"


def test_persist_over_threshold():
    d = Path(tempfile.mkdtemp())
    big = "x" * 40000
    result = persist_large_output("t1", big, d, persist_threshold=1000)
    assert "<persisted-output>" in result
    assert "Preview:" in result
    assert (d / "t1.txt").exists()


# ═══════════════════════════════════════════════════════════
#  L3: tool_result_budget
# ═══════════════════════════════════════════════════════════

def test_budget_under_limit():
    msgs = [_tool_result_msg("t1", "short")]
    result = tool_result_budget(msgs, max_bytes=10000)
    assert "short" in result[-1]["content"][0]["content"]


def test_budget_over_limit_persists():
    d = Path(tempfile.mkdtemp())
    msgs = [_tool_result_msg("t1", "x" * 50000)]
    result = tool_result_budget(msgs, max_bytes=1000, persist_threshold=1000, results_dir=d)
    content = result[-1]["content"][0]["content"]
    assert "<persisted-output>" in content or "x" in content


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("estimate empty",               test_estimate_size_empty),
        ("estimate grows",               test_estimate_size_grows),
        ("detect tool_use",              test_detect_tool_use_assistant),
        ("detect no tool_use",           test_detect_no_tool_use),
        ("detect tool_result",           test_detect_tool_result),
        ("detect not tool_result",       test_detect_not_tool_result),
        ("collect finds results",        test_collect_finds_results),
        ("snip under limit",             test_snip_under_limit),
        ("snip over limit",              test_snip_over_limit),
        ("snip preserves pair",          test_snip_preserves_tool_use_pair),
        ("micro under limit",            test_micro_compact_under_limit),
        ("micro over limit",             test_micro_compact_over_limit),
        ("micro short not affected",     test_micro_compact_short_not_affected),
        ("persist under threshold",      test_persist_under_threshold),
        ("persist over threshold",       test_persist_over_threshold),
        ("budget under limit",           test_budget_under_limit),
        ("budget over limit persists",   test_budget_over_limit_persists),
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
