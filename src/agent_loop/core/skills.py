"""技能系统 —— 两层按需加载。

Layer 1: 启动时扫描 skills/ 目录 → 生成 catalog 注入 system prompt（~100 tokens）
Layer 2: 模型调用 load_skill(name) → 返回完整 SKILL.md（~2000 tokens），用完即弃
"""

from pathlib import Path

import yaml

# 全局 registry：{name: {name, description, content}}
_SKILL_REGISTRY: dict[str, dict] = {}


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    """解析 SKILL.md 的 YAML frontmatter。返回 (meta, body)。"""
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    try:
        meta = yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError:
        meta = {}
    return meta, parts[2].strip()


def scan_skills(skills_dir: Path) -> int:
    """扫描技能目录，填充 _SKILL_REGISTRY。

    Args:
        skills_dir: SKILL.md 所在目录的父目录（如 project/skills/）。

    Returns:
        发现的技能数量。
    """
    global _SKILL_REGISTRY
    _SKILL_REGISTRY.clear()

    if not skills_dir.exists():
        return 0

    for d in sorted(skills_dir.iterdir()):
        if not d.is_dir():
            continue
        manifest = d / "SKILL.md"
        if not manifest.exists():
            continue
        raw = manifest.read_text(encoding="utf-8")
        meta, _ = _parse_frontmatter(raw)
        name = meta.get("name", d.name)
        desc = meta.get(
            "description",
            raw.split("\n")[0].lstrip("#").strip(),
        )
        _SKILL_REGISTRY[name] = {
            "name": name,
            "description": desc,
            "content": raw,
        }

    return len(_SKILL_REGISTRY)


def list_skills() -> str:
    """生成 skill catalog 文本（Layer 1，注入 system prompt）。"""
    if not _SKILL_REGISTRY:
        return "(no skills available)"
    lines = []
    for s in _SKILL_REGISTRY.values():
        lines.append(f"- {s['name']}: {s['description']}")
    return "\n".join(lines)


def load_skill(name: str) -> str:
    """按名加载完整 SKILL.md 内容（Layer 2，按需返回）。"""
    skill = _SKILL_REGISTRY.get(name)
    if not skill:
        return f"Skill not found: {name}"
    return skill["content"]


def get_skill_count() -> int:
    return len(_SKILL_REGISTRY)
