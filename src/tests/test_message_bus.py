"""MessageBus 测试 —— send / read_inbox / peek。

用法:
    cd mini-cc/src
    python tests/test_message_bus.py
"""

import os
import sys
import tempfile
from pathlib import Path

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core.message_bus import MessageBus


_mail_dir = Path(tempfile.mkdtemp(prefix="mini-cc-mail-"))
bus = MessageBus(_mail_dir)


def teardown():
    import shutil
    shutil.rmtree(_mail_dir, ignore_errors=True)


# ═══════════════════════════════════════════════════════════
#  send / read_inbox
# ═══════════════════════════════════════════════════════════

def test_send_and_read():
    bus.send("lead", "researcher", "find API docs")
    msgs = bus.read_inbox("researcher")
    assert len(msgs) == 1
    assert msgs[0]["from"] == "lead"
    assert msgs[0]["to"] == "researcher"
    assert "API docs" in msgs[0]["content"]


def test_read_is_destructive():
    bus.send("a", "b", "msg1")
    msgs1 = bus.read_inbox("b")
    assert len(msgs1) == 1
    msgs2 = bus.read_inbox("b")
    assert msgs2 == []  # 第二次读为空


def test_read_empty_inbox():
    assert bus.read_inbox("nonexistent") == []


def test_multiple_messages():
    bus.send("a", "lead", "msg1")
    bus.send("b", "lead", "msg2")
    msgs = bus.read_inbox("lead")
    assert len(msgs) == 2


# ═══════════════════════════════════════════════════════════
#  peek
# ═══════════════════════════════════════════════════════════

def test_peek_true():
    bus.send("a", "lead", "hello")
    assert bus.peek("lead") is True


def test_peek_false():
    assert bus.peek("no_such_agent") is False


def test_peek_after_read():
    bus.send("a", "lead", "msg")
    bus.read_inbox("lead")
    assert bus.peek("lead") is False  # 读过后文件已删除


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("send and read",         test_send_and_read),
        ("read destructive",      test_read_is_destructive),
        ("read empty",            test_read_empty_inbox),
        ("multiple messages",     test_multiple_messages),
        ("peek true",             test_peek_true),
        ("peek false",            test_peek_false),
        ("peek after read",       test_peek_after_read),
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
