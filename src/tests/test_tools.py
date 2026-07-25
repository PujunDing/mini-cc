"""工具层完整测试 —— 覆盖 ToolRegistry + 全部 5 个工具 + safe_path。

用法:
    cd mini-cc/src
    python tests/test_tools.py
"""

import os
import sys
import tempfile
from pathlib import Path

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.tools import safe_path
from agent_loop.tools.base import ToolRegistry
from agent_loop.tools.bash import BashTool
from agent_loop.tools.read import ReadTool
from agent_loop.tools.write import WriteTool
from agent_loop.tools.edit import EditTool
from agent_loop.tools.glob import GlobTool

# ── 临时工作区 ──────────────────────────────────────────
_workspace = Path(tempfile.mkdtemp(prefix="mini-cc-test-"))
print(f"workspace: {_workspace}")


def setup_workspace():
    """在临时目录下创建测试文件结构。"""
    (_workspace / "sub").mkdir(parents=True, exist_ok=True)
    (_workspace / "a.txt").write_text("line 1\nline 2\nline 3\nline 4\nline 5\n")
    (_workspace / "edit_test.txt").write_text("line 1\nline 2\nline 3\n")
    (_workspace / "sub" / "b.py").write_text("print('hello')\n")
    (_workspace / "sub" / "c.py").write_text("# comment\n")


def teardown_workspace():
    """清理临时目录。"""
    import shutil
    shutil.rmtree(_workspace, ignore_errors=True)


def make_registry():
    """创建注册了全部 5 个工具的 ToolRegistry。"""
    r = ToolRegistry()
    r.register(BashTool(workspace=_workspace))
    r.register(ReadTool(workspace=_workspace))
    r.register(WriteTool(workspace=_workspace))
    r.register(EditTool(workspace=_workspace))
    r.register(GlobTool(workspace=_workspace))
    return r


# ═══════════════════════════════════════════════════════════
#  safe_path
# ═══════════════════════════════════════════════════════════

def test_safe_path_valid():
    p = safe_path("a.txt", _workspace)
    assert p == (_workspace / "a.txt").resolve()


def test_safe_path_subdir():
    p = safe_path("sub/b.py", _workspace)
    assert p == (_workspace / "sub" / "b.py").resolve()


def test_safe_path_traversal_blocked():
    try:
        safe_path("../etc/passwd", _workspace)
        assert False, "should have raised ValueError"
    except ValueError:
        pass


def test_safe_path_absolute_blocked():
    try:
        safe_path("/etc/passwd", _workspace)
        assert False, "should have raised ValueError"
    except ValueError:
        pass


# ═══════════════════════════════════════════════════════════
#  ToolRegistry
# ═══════════════════════════════════════════════════════════

def test_registry_registers_five_tools():
    r = make_registry()
    defs = r.get_definitions()
    names = {d["name"] for d in defs}
    assert names == {"bash", "read_file", "write_file", "edit_file", "glob"}
    assert len(defs) == 5


def test_registry_get():
    r = make_registry()
    assert r.get("bash") is not None
    assert r.get("read_file") is not None
    assert r.get("nonexistent") is None


def test_registry_execute_unknown_tool():
    r = make_registry()
    result = r.execute("no_such_tool", foo="bar")
    assert "Error" in result
    assert "no_such_tool" in result


def test_registry_tool_definition_has_required_fields():
    r = make_registry()
    for d in r.get_definitions():
        assert "name" in d
        assert "description" in d
        assert "input_schema" in d
        assert "type" in d["input_schema"]


# ═══════════════════════════════════════════════════════════
#  ReadTool
# ═══════════════════════════════════════════════════════════

def test_read_existing_file():
    r = make_registry()
    result = r.execute("read_file", path="a.txt")
    assert "line 1" in result
    assert "line 5" in result


def test_read_with_limit():
    r = make_registry()
    result = r.execute("read_file", path="a.txt", limit=2)
    lines = result.splitlines()
    assert len(lines) == 3  # 2 content + 1 truncation notice
    assert "more lines" in lines[-1]


def test_read_limit_larger_than_file():
    r = make_registry()
    result = r.execute("read_file", path="a.txt", limit=100)
    assert "more lines" not in result


def test_read_nonexistent_file():
    r = make_registry()
    result = r.execute("read_file", path="no_such_file.txt")
    assert "Error" in result


def test_read_traversal_blocked():
    r = make_registry()
    result = r.execute("read_file", path="../../../etc/passwd")
    assert "Error" in result


# ═══════════════════════════════════════════════════════════
#  WriteTool
# ═══════════════════════════════════════════════════════════

def test_write_new_file():
    r = make_registry()
    target = "_test_write.txt"
    result = r.execute("write_file", path=target, content="hello world")
    assert "Wrote" in result
    assert (_workspace / target).exists()
    assert (_workspace / target).read_text() == "hello world"


def test_write_creates_parent_dirs():
    r = make_registry()
    target = "deep/nested/file.txt"
    r.execute("write_file", path=target, content="nested")
    assert (_workspace / target).exists()
    assert (_workspace / target).read_text() == "nested"


def test_write_overwrite_existing():
    r = make_registry()
    target = "a.txt"
    r.execute("write_file", path=target, content="overwritten")
    assert (_workspace / target).read_text() == "overwritten"


def test_write_traversal_blocked():
    r = make_registry()
    result = r.execute("write_file", path="../../../escape.txt", content="bad")
    assert "Error" in result


# ═══════════════════════════════════════════════════════════
#  EditTool
# ═══════════════════════════════════════════════════════════

def test_edit_simple_replace():
    r = make_registry()
    result = r.execute("edit_file", path="edit_test.txt",
                       old_text="line 1", new_text="LINE ONE")
    assert "Edited" in result
    content = (_workspace / "edit_test.txt").read_text()
    assert "LINE ONE" in content
    assert "line 1" not in content


def test_edit_text_not_found():
    r = make_registry()
    result = r.execute("edit_file", path="edit_test.txt",
                       old_text="nonexistent text xyzzz", new_text="x")
    assert "Error" in result
    assert "not found" in result


def test_edit_only_first_occurrence():
    (_workspace / "dup.txt").write_text("foo bar foo baz")
    r = make_registry()
    r.execute("edit_file", path="dup.txt", old_text="foo", new_text="qux")
    content = (_workspace / "dup.txt").read_text()
    assert content == "qux bar foo baz"


def test_edit_traversal_blocked():
    r = make_registry()
    result = r.execute("edit_file", path="../../../etc/passwd",
                       old_text="root", new_text="hack")
    assert "Error" in result


# ═══════════════════════════════════════════════════════════
#  GlobTool
# ═══════════════════════════════════════════════════════════

def test_glob_all_py_files():
    r = make_registry()
    result = r.execute("glob", pattern="**/*.py")
    files = result.splitlines()
    assert any("b.py" in f for f in files)
    assert any("c.py" in f for f in files)


def test_glob_single_file():
    r = make_registry()
    result = r.execute("glob", pattern="a.txt")
    assert "a.txt" in result


def test_glob_no_match():
    r = make_registry()
    result = r.execute("glob", pattern="*.xyzzy")
    assert "(no matches)" in result


def test_glob_filtered_to_workspace():
    r = make_registry()
    result = r.execute("glob", pattern="../*.py")
    assert result == "(no matches)" or "Error" in result


# ═══════════════════════════════════════════════════════════
#  BashTool
# ═══════════════════════════════════════════════════════════

def test_bash_echo():
    r = make_registry()
    result = r.execute("bash", command="echo hello-bash")
    assert "hello-bash" in result


def test_bash_ls():
    r = make_registry()
    result = r.execute("bash", command="ls")
    assert "a.txt" in result
    assert "sub" in result


def test_bash_dangerous_blocked():
    r = make_registry()
    result = r.execute("bash", command="sudo rm -rf /")
    assert "Dangerous" in result


def test_bash_invalid_command():
    r = make_registry()
    result = r.execute("bash", command="nonexistent_cmd_xyzzy_12345")
    # 无效命令在不同系统上的错误信息不同（中文/英文），只验证非空且非成功
    assert len(result) > 5
    assert "nonexistent_cmd_xyzzy_12345" in result


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    setup_workspace()

    tests = [
        # safe_path
        ("safe_path valid",                    test_safe_path_valid),
        ("safe_path subdir",                   test_safe_path_subdir),
        ("safe_path traversal blocked",        test_safe_path_traversal_blocked),
        ("safe_path absolute blocked",         test_safe_path_absolute_blocked),
        # Registry
        ("registry registers 5 tools",         test_registry_registers_five_tools),
        ("registry get",                       test_registry_get),
        ("registry execute unknown",           test_registry_execute_unknown_tool),
        ("registry definition fields",         test_registry_tool_definition_has_required_fields),
        # ReadTool
        ("read existing file",                 test_read_existing_file),
        ("read with limit",                    test_read_with_limit),
        ("read limit > file length",           test_read_limit_larger_than_file),
        ("read nonexistent",                   test_read_nonexistent_file),
        ("read traversal blocked",             test_read_traversal_blocked),
        # WriteTool
        ("write new file",                     test_write_new_file),
        ("write creates parent dirs",          test_write_creates_parent_dirs),
        ("write overwrite existing",           test_write_overwrite_existing),
        ("write traversal blocked",            test_write_traversal_blocked),
        # EditTool
        ("edit simple replace",                test_edit_simple_replace),
        ("edit text not found",                test_edit_text_not_found),
        ("edit only first occurrence",         test_edit_only_first_occurrence),
        ("edit traversal blocked",             test_edit_traversal_blocked),
        # GlobTool
        ("glob all py files",                  test_glob_all_py_files),
        ("glob single file",                   test_glob_single_file),
        ("glob no match",                      test_glob_no_match),
        ("glob filtered to workspace",         test_glob_filtered_to_workspace),
        # BashTool
        ("bash echo",                          test_bash_echo),
        ("bash ls",                            test_bash_ls),
        ("bash dangerous blocked",             test_bash_dangerous_blocked),
        ("bash invalid command",               test_bash_invalid_command),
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

    teardown_workspace()
    print(f"\n{passed} passed, {failed} failed, {len(tests)} total")
    if failed > 0:
        sys.exit(1)
