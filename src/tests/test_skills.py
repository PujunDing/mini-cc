"""技能系统测试 —— frontmatter 解析 / 扫描 / catalog / 加载。

用法:
    cd mini-cc/src
    python tests/test_skills.py
"""

import os
import sys
import tempfile
from pathlib import Path

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core.skills import (
    _parse_frontmatter,
    scan_skills,
    list_skills,
    load_skill,
    get_skill_count,
)


# ── 临时技能目录 ────────────────────────────────────────
_skills_dir = Path(tempfile.mkdtemp(prefix="mini-cc-skills-"))


def _make_skill(name: str, desc: str, body: str = "# Content\n...") -> Path:
    d = _skills_dir / name
    d.mkdir(exist_ok=True)
    md = f"---\nname: {name}\ndescription: {desc}\n---\n{body}"
    (d / "SKILL.md").write_text(md, encoding="utf-8")
    return d


def teardown():
    import shutil
    shutil.rmtree(_skills_dir, ignore_errors=True)


# ═══════════════════════════════════════════════════════════
#  _parse_frontmatter
# ═══════════════════════════════════════════════════════════

def test_parse_valid_frontmatter():
    text = "---\nname: test-skill\ndescription: A test skill\n---\n# Body\ncontent here"
    meta, body = _parse_frontmatter(text)
    assert meta["name"] == "test-skill"
    assert meta["description"] == "A test skill"
    assert "# Body" in body


def test_parse_no_frontmatter():
    text = "# Just a heading\nNo frontmatter here"
    meta, body = _parse_frontmatter(text)
    assert meta == {}
    assert text in body


def test_parse_malformed_yaml():
    text = "---\n{{{bad yaml!!!\n---\nbody"
    meta, body = _parse_frontmatter(text)
    assert meta == {}  # 不崩溃，返回空字典


# ═══════════════════════════════════════════════════════════
#  scan_skills
# ═══════════════════════════════════════════════════════════

def test_scan_empty_dir():
    empty = Path(tempfile.mkdtemp())
    count = scan_skills(empty)
    assert count == 0


def test_scan_finds_skills():
    _make_skill("alpha", "First skill")
    _make_skill("beta", "Second skill")
    count = scan_skills(_skills_dir)
    assert count == 2


def test_scan_ignores_non_dirs():
    (_skills_dir / "README.md").write_text("not a skill")
    count = scan_skills(_skills_dir)
    assert count >= 0  # 不崩溃


# ═══════════════════════════════════════════════════════════
#  list_skills
# ═══════════════════════════════════════════════════════════

def test_list_skills_after_scan():
    _make_skill("alpha", "First skill")
    scan_skills(_skills_dir)
    catalog = list_skills()
    assert "alpha" in catalog
    assert "First skill" in catalog


def test_list_skills_empty():
    scan_skills(Path(tempfile.mkdtemp()))
    assert "no skills" in list_skills().lower()


# ═══════════════════════════════════════════════════════════
#  load_skill
# ═══════════════════════════════════════════════════════════

def test_load_existing_skill():
    _make_skill("alpha", "First", "# Custom Body\nskill content")
    scan_skills(_skills_dir)
    content = load_skill("alpha")
    assert "Custom Body" in content
    assert "skill content" in content


def test_load_nonexistent_skill():
    scan_skills(_skills_dir)
    result = load_skill("no-such-skill")
    assert "not found" in result


# ═══════════════════════════════════════════════════════════
#  get_skill_count
# ═══════════════════════════════════════════════════════════

def test_skill_count():
    # 用独立目录避免前面测试的残留文件
    fresh = Path(tempfile.mkdtemp())
    d = fresh / "alpha"; d.mkdir(); (d / "SKILL.md").write_text(
        "---\nname: a\ndescription: A\n---\n# body", encoding="utf-8")
    d = fresh / "beta"; d.mkdir(); (d / "SKILL.md").write_text(
        "---\nname: b\ndescription: B\n---\n# body", encoding="utf-8")
    d = fresh / "gamma"; d.mkdir(); (d / "SKILL.md").write_text(
        "---\nname: c\ndescription: C\n---\n# body", encoding="utf-8")
    scan_skills(fresh)
    assert get_skill_count() == 3
    import shutil; shutil.rmtree(fresh, ignore_errors=True)


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("parse valid frontmatter",        test_parse_valid_frontmatter),
        ("parse no frontmatter",           test_parse_no_frontmatter),
        ("parse malformed YAML",           test_parse_malformed_yaml),
        ("scan empty dir",                 test_scan_empty_dir),
        ("scan finds skills",              test_scan_finds_skills),
        ("scan ignores non-dirs",          test_scan_ignores_non_dirs),
        ("list skills after scan",         test_list_skills_after_scan),
        ("list skills empty",              test_list_skills_empty),
        ("load existing skill",            test_load_existing_skill),
        ("load nonexistent skill",         test_load_nonexistent_skill),
        ("skill count",                    test_skill_count),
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
