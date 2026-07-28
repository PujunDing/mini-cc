"""UI 层测试 —— output_util / capture_print / extract_last_assistant_text。

用法:
    cd mini-cc/src
    python tests/test_ui.py
"""

import os
import sys

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

import builtins
from agent_loop.core.output_util import capture_print, extract_last_assistant_text


# ═══════════════════════════════════════════════════════════
#  capture_print
# ═══════════════════════════════════════════════════════════

def test_capture_print_captures_output():
    buf = []
    with capture_print(lambda t, e: buf.append((t, e))):
        print("hello")
        print("world")

    assert len(buf) == 2
    assert buf[0] == ("hello", "\n")
    assert buf[1] == ("world", "\n")


def test_capture_print_restores_original():
    orig = builtins.print
    with capture_print(lambda t, e: None):
        pass
    assert builtins.print is orig


def test_capture_print_restores_on_exception():
    orig = builtins.print
    try:
        with capture_print(lambda t, e: None):
            raise ValueError("boom")
    except ValueError:
        pass
    assert builtins.print is orig


def test_capture_print_end_param():
    buf = []
    with capture_print(lambda t, e: buf.append(e)):
        print("a", "b", end="!")
    assert buf == ["!"]


# ═══════════════════════════════════════════════════════════
#  extract_last_assistant_text
# ═══════════════════════════════════════════════════════════

class FakeBlock:
    def __init__(self, block_type, text=""):
        self.type = block_type
        self.text = text


def test_extract_text_from_content_blocks():
    history = [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": [
            FakeBlock("text", "Hello"),
            FakeBlock("tool_use"),
            FakeBlock("text", " world"),
        ]},
    ]
    result = extract_last_assistant_text(history)
    assert result == "Hello\n world"


def test_extract_text_string_content():
    history = [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "plain text reply"},
    ]
    result = extract_last_assistant_text(history)
    assert result == "plain text reply"


def test_extract_text_empty_history():
    assert extract_last_assistant_text([]) == ""


def test_extract_text_no_assistant():
    history = [{"role": "user", "content": "hi"}]
    assert extract_last_assistant_text(history) == ""


def test_extract_text_skips_empty_blocks():
    history = [
        {"role": "assistant", "content": [
            FakeBlock("text", ""),
            FakeBlock("text", "  "),
            FakeBlock("text", "real content"),
        ]},
    ]
    result = extract_last_assistant_text(history)
    assert result == "real content"


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("capture print captures",         test_capture_print_captures_output),
        ("capture print restores",         test_capture_print_restores_original),
        ("capture print restores on exc",  test_capture_print_restores_on_exception),
        ("capture print end param",        test_capture_print_end_param),
        ("extract from blocks",            test_extract_text_from_content_blocks),
        ("extract string content",         test_extract_text_string_content),
        ("extract empty history",          test_extract_text_empty_history),
        ("extract no assistant",           test_extract_text_no_assistant),
        ("extract skips empty",            test_extract_text_skips_empty_blocks),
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
