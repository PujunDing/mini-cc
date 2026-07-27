"""系统提示词组装测试 —— sections 注册 / assemble / 缓存。

用法:
    cd mini-cc/src
    python tests/test_context.py
"""

import os
import sys

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core.context import (
    PROMPT_SECTIONS,
    register_sections,
    assemble_system_prompt,
    get_system_prompt,
)


def _clear():
    PROMPT_SECTIONS.clear()
    # Reset cache
    import agent_loop.core.context as ctx
    ctx._last_key = None
    ctx._last_prompt = None


# ═══════════════════════════════════════════════════════════
#  register_sections
# ═══════════════════════════════════════════════════════════

def test_register_sections():
    _clear()
    register_sections({"identity": "You are mini-cc.", "plan": "Use plan."})
    assert "identity" in PROMPT_SECTIONS
    assert PROMPT_SECTIONS["identity"] == "You are mini-cc."


def test_register_updates_existing():
    _clear()
    register_sections({"identity": "v1"})
    register_sections({"identity": "v2"})
    assert PROMPT_SECTIONS["identity"] == "v2"


# ═══════════════════════════════════════════════════════════
#  assemble_system_prompt
# ═══════════════════════════════════════════════════════════

def test_assemble_basic():
    _clear()
    register_sections({"identity": "I am mini-cc.", "workspace": "Workspace: {workspace}"})
    ctx = {"workspace": "/tmp/test"}
    result = assemble_system_prompt(ctx)
    assert "I am mini-cc." in result
    assert "/tmp/test" in result


def test_assemble_with_skills():
    _clear()
    register_sections({"identity": "ID", "skills": "Skills:"})
    ctx = {"workspace": "/tmp", "skill_catalog": "- skill-a: desc"}
    result = assemble_system_prompt(ctx)
    assert "skill-a" in result


def test_assemble_without_skills():
    _clear()
    register_sections({"identity": "ID", "skills": "Skills:"})
    ctx = {"workspace": "/tmp", "skill_catalog": ""}
    result = assemble_system_prompt(ctx)
    assert "Skills:" not in result


def test_assemble_with_memory():
    _clear()
    register_sections({"identity": "ID", "memory": "Memories:"})
    ctx = {"workspace": "/tmp", "memory_index": "- [pref](file.md) — desc"}
    result = assemble_system_prompt(ctx)
    assert "[pref]" in result


def test_assemble_without_memory():
    _clear()
    register_sections({"identity": "ID", "memory": "Memories:"})
    ctx = {"workspace": "/tmp", "memory_index": ""}
    result = assemble_system_prompt(ctx)
    assert "Memories:" not in result


# ═══════════════════════════════════════════════════════════
#  缓存
# ═══════════════════════════════════════════════════════════

def test_cache_hit_same_context():
    _clear()
    register_sections({"identity": "ID"})
    ctx = {"workspace": "/tmp", "skill_catalog": "", "memory_index": ""}
    p1 = get_system_prompt(ctx)
    p2 = get_system_prompt(ctx)
    assert p1 == p2
    assert p1 is p2  # 同一个对象 → 缓存命中


def test_cache_miss_different_context():
    _clear()
    register_sections({"identity": "ID", "skills": "Skills:"})
    ctx1 = {"workspace": "/tmp", "skill_catalog": "", "memory_index": ""}
    ctx2 = {"workspace": "/tmp", "skill_catalog": "- s: desc", "memory_index": ""}
    p1 = get_system_prompt(ctx1)
    p2 = get_system_prompt(ctx2)
    assert p1 != p2


def test_cache_ignores_transient_fields():
    """tool_count 之外的 transient 字段不参与缓存。"""
    _clear()
    register_sections({"identity": "ID"})
    ctx = {"workspace": "/tmp", "skill_catalog": "", "memory_index": "", "tool_count": 5}
    p1 = get_system_prompt(ctx)
    ctx["tool_count"] = 8
    p2 = get_system_prompt(ctx)
    # tool_count 变了但 prompt 不变 → 缓存命中（内容相同）
    assert p1 is p2


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("register sections",            test_register_sections),
        ("register updates existing",    test_register_updates_existing),
        ("assemble basic",               test_assemble_basic),
        ("assemble with skills",         test_assemble_with_skills),
        ("assemble without skills",      test_assemble_without_skills),
        ("assemble with memory",         test_assemble_with_memory),
        ("assemble without memory",      test_assemble_without_memory),
        ("cache hit same context",       test_cache_hit_same_context),
        ("cache miss different context", test_cache_miss_different_context),
        ("cache ignores transient",      test_cache_ignores_transient_fields),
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
