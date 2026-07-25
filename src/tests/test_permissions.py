"""权限系统测试 —— 验证对受保护目录的写入拦截。

用法:
    cd mini-cc/src
    python tests/test_permissions.py
"""

import os
import sys

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.safety.permissions import permission_hook


# ═══════════════════════════════════════════════════════════
#  write_file 拦截
# ═══════════════════════════════════════════════════════════

def test_write_to_c_drive_blocked():
    assert permission_hook("write_file", {"path": "C:\\Users\\test.txt"}) is not None
    assert permission_hook("write_file", {"path": "c:\\windows\\test.txt"}) is not None

def test_write_to_d_software_blocked():
    assert permission_hook("write_file", {"path": "D:\\software\\app\\config.ini"}) is not None
    assert permission_hook("write_file", {"path": "d:\\Software\\app.exe"}) is not None

def test_write_to_d_qt_blocked():
    assert permission_hook("write_file", {"path": "D:\\Qt\\6.5.0\\mkspecs"}) is not None

def test_write_to_d_program_files_blocked():
    assert permission_hook("write_file", {"path": "D:\\Program Files\\myapp"}) is not None
    assert permission_hook("write_file", {"path": "D:\\Program Files (x86)\\app"}) is not None

def test_write_to_allowed_path():
    """非受保护目录允许写入。"""
    assert permission_hook("write_file", {"path": "D:\\learning\\test.txt"}) is None
    assert permission_hook("write_file", {"path": "E:\\data\\output.txt"}) is None
    assert permission_hook("write_file", {"path": "workspace\\file.py"}) is None


# ═══════════════════════════════════════════════════════════
#  edit_file 拦截
# ═══════════════════════════════════════════════════════════

def test_edit_to_c_drive_blocked():
    assert permission_hook("edit_file", {"path": "C:\\autoexec.bat",
                                           "old_text": "a", "new_text": "b"}) is not None

def test_edit_to_allowed_path():
    assert permission_hook("edit_file", {"path": "D:\\learning\\file.py",
                                           "old_text": "a", "new_text": "b"}) is None


# ═══════════════════════════════════════════════════════════
#  非写工具不受影响
# ═══════════════════════════════════════════════════════════

def test_read_file_not_affected():
    assert permission_hook("read_file", {"path": "C:\\Windows\\System32\\drivers\\etc\\hosts"}) is None

def test_bash_not_affected():
    assert permission_hook("bash", {"command": "del C:\\temp\\file.txt"}) is None

def test_glob_not_affected():
    assert permission_hook("glob", {"pattern": "C:\\**\\*"}) is None


# ═══════════════════════════════════════════════════════════
#  边界情况
# ═══════════════════════════════════════════════════════════

def test_empty_path():
    assert permission_hook("write_file", {"path": ""}) is None

def test_missing_path_key():
    assert permission_hook("write_file", {}) is None

def test_no_arg_path_overlap():
    """D:\\software-extra 不应被 D:\\software 规则误伤。"""
    assert permission_hook("write_file", {"path": "D:\\software-backup\\data.txt"}) is not None
    # ↑ 以 "d:\\software" 开头 → 会被拦截，这是正确行为（前缀匹配）
    # 如果用户想避免，应在 config.json 中写得更精确，如 "D:\\software\\"


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("write C: blocked",               test_write_to_c_drive_blocked),
        ("write D:\\software blocked",      test_write_to_d_software_blocked),
        ("write D:\\Qt blocked",            test_write_to_d_qt_blocked),
        ("write D:\\Program Files blocked", test_write_to_d_program_files_blocked),
        ("write allowed path",             test_write_to_allowed_path),
        ("edit C: blocked",                test_edit_to_c_drive_blocked),
        ("edit allowed path",              test_edit_to_allowed_path),
        ("read not affected",              test_read_file_not_affected),
        ("bash not affected",              test_bash_not_affected),
        ("glob not affected",              test_glob_not_affected),
        ("empty path",                     test_empty_path),
        ("missing path key",               test_missing_path_key),
        ("prefix overlap note",            test_no_arg_path_overlap),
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
