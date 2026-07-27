"""系统提示词组装 —— 片段 dict + 按 context 按需拼接 + 确定性缓存。

PROMPT_SECTIONS 是 topic-keyed 的 dict，assemble() 根据 context 实际状态
决定哪些片段需要加入。get_system_prompt() 用 json.dumps 做确定性缓存，
context 不变时不重拼——既省 CPU 也保 API prompt cache。
"""

import json


# ── 提示词片段 ────────────────────────────────────────────

PROMPT_SECTIONS: dict[str, str] = {}


def register_sections(sections: dict[str, str]) -> None:
    """注册提示词片段。key 为片段名，value 为片段文本。"""
    PROMPT_SECTIONS.update(sections)


# ═══════════════════════════════════════════════════════════
#  组装 & 缓存
# ═══════════════════════════════════════════════════════════

def assemble_system_prompt(context: dict) -> str:
    """根据 context 按需选择并拼接提示词片段。

    context 中存在的 key 对应同名的 PROMPT_SECTIONS 片段。
    仅当 context 中的值非空/非零时，对应片段才被包含。
    """
    sections = []

    # identity — 始终包含
    if "identity" in PROMPT_SECTIONS:
        sections.append(PROMPT_SECTIONS["identity"])

    # workspace — 用 context 中的实际路径
    ws = context.get("workspace", "")
    if ws and "workspace" in PROMPT_SECTIONS:
        sections.append(PROMPT_SECTIONS["workspace"].format(workspace=ws))

    # skills catalog — 有技能时包含
    if context.get("skill_catalog") and "skills" in PROMPT_SECTIONS:
        sections.append(
            f"{PROMPT_SECTIONS['skills']}\n{context['skill_catalog']}"
        )

    # memory index — 有记忆时包含
    if context.get("memory_index") and "memory" in PROMPT_SECTIONS:
        sections.append(
            f"{PROMPT_SECTIONS['memory']}\n{context['memory_index']}"
        )

    # plan / subagent / compact 说明 — 始终包含（在 identity 同段）
    for key in ["plan", "subagent", "compact"]:
        if key in PROMPT_SECTIONS:
            sections.append(PROMPT_SECTIONS[key])

    # 用户自定义额外片段（context 中有但不在固定 key 中的）
    for key, val in context.items():
        if key not in {"workspace", "skill_catalog", "memory_index", "tool_count"}:
            if isinstance(val, str) and val.strip():
                sections.append(val)

    return "\n\n".join(sections)


# 缓存
_last_key: str | None = None
_last_prompt: str | None = None


def get_system_prompt(context: dict) -> str:
    """获取系统提示词。context 未变时返回缓存。

    context 中不变的字段（workspace/skill_catalog/memory_index/tool_count）
    参与缓存 key 计算；时间戳等可变字段应排除。
    """
    global _last_key, _last_prompt

    # 只取静态字段做 key（排除可能频繁变化的值）
    stable = {
        k: v for k, v in context.items()
        if k in ("workspace", "skill_catalog", "memory_index", "tool_count", "blocked_paths")
    }
    key = json.dumps(stable, sort_keys=True, ensure_ascii=False, default=str)

    if key == _last_key and _last_prompt is not None:
        return _last_prompt

    _last_key = key
    _last_prompt = assemble_system_prompt(context)
    return _last_prompt
