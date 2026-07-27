"""记忆系统测试 —— 写入 / 索引 / 读取 / 重建。

用法:
    cd mini-cc/src
    python tests/test_memory.py
"""

import os
import sys
import tempfile
from pathlib import Path

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core.memory import (
    write_memory_file,
    rebuild_index,
    read_memory_index,
    _parse_frontmatter,
    _list_memory_files,
)


# ── 临时记忆目录 ────────────────────────────────────────
_mem_dir = Path(tempfile.mkdtemp(prefix="mini-cc-mem-"))


def teardown():
    import shutil
    shutil.rmtree(_mem_dir, ignore_errors=True)


# ═══════════════════════════════════════════════════════════
#  _parse_frontmatter
# ═══════════════════════════════════════════════════════════

def test_parse_frontmatter():
    text = "---\nname: test\ndescription: A test\ntype: user\n---\nbody here"
    meta, body = _parse_frontmatter(text)
    assert meta["name"] == "test"
    assert meta["description"] == "A test"
    assert meta["type"] == "user"
    assert "body here" in body


def test_parse_no_frontmatter():
    text = "# No frontmatter"
    meta, body = _parse_frontmatter(text)
    assert meta == {}


# ═══════════════════════════════════════════════════════════
#  write_memory_file + rebuild_index + read_memory_index
# ═══════════════════════════════════════════════════════════

def test_write_and_index():
    write_memory_file("Test Mem", "user", "A test memory", "Full body.", _mem_dir)
    idx = read_memory_index(_mem_dir)
    assert "Test Mem" in idx
    assert "A test memory" in idx


def test_rebuild_clears_deleted():
    # 写入两条
    write_memory_file("Keep", "user", "Keep desc", "body", _mem_dir)
    write_memory_file("Remove", "project", "Remove desc", "body", _mem_dir)
    # 删除一条的文件
    for f in _mem_dir.glob("*.md"):
        if "remove" in f.name.lower():
            f.unlink()
    # 重建索引
    rebuild_index(_mem_dir)
    idx = read_memory_index(_mem_dir)
    assert "Keep" in idx
    assert "Remove" not in idx


def test_list_memory_files():
    write_memory_file("Alpha", "user", "First", "body", _mem_dir)
    write_memory_file("Beta", "project", "Second", "body", _mem_dir)
    files = _list_memory_files(_mem_dir)
    names = {f["name"] for f in files}
    assert "Alpha" in names
    assert "Beta" in names


def test_memory_file_content():
    write_memory_file("Detail", "feedback", "Detailed memory",
                      "This is detailed content.", _mem_dir)
    files = _list_memory_files(_mem_dir)
    found = [f for f in files if f["name"] == "Detail"]
    assert len(found) == 1
    assert found[0]["type"] == "feedback"
    assert "detailed content" in found[0]["body"]


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("parse frontmatter",         test_parse_frontmatter),
        ("parse no frontmatter",      test_parse_no_frontmatter),
        ("write and index",           test_write_and_index),
        ("rebuild clears deleted",    test_rebuild_clears_deleted),
        ("list memory files",         test_list_memory_files),
        ("memory file content",       test_memory_file_content),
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
