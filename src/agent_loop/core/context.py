"""上下文组装 —— 从 config.json 读取 system prompt 模板 + 注入技能目录。

模板来自 Config.system_prompt，支持 {workspace} 占位符。
技能目录（如有）在格式化后追加，不依赖模板中有占位符。
"""


def build_system_prompt(template: str, workspace: str, skill_catalog: str = "") -> str:
    """用运行时变量填充 system prompt 模板，并附加技能目录。

    Args:
        template: prompt 模板（来自 config.json），支持 {workspace} 占位符。
        workspace: 工作区目录路径。
        skill_catalog: 技能目录文本（如无技能则为空或 "(no skills available)"）。
    """
    prompt = template.format(workspace=workspace)
    if skill_catalog and "(no skills" not in skill_catalog:
        prompt += (
            f"\n\nSkills available:\n{skill_catalog}\n"
            "Use load_skill to get full details when needed."
        )
    return prompt
