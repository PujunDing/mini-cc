"""技能加载工具 —— 按需返回完整 SKILL.md 内容。"""

from agent_loop.core.skills import load_skill
from agent_loop.tools.base import Tool


class LoadSkillTool(Tool):
    name = "load_skill"
    description = "Load the full content of a skill by name."
    input_schema = {
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": "Skill name to load.",
            },
        },
        "required": ["name"],
    }

    def execute(self, name: str, **kwargs) -> str:
        return load_skill(name)
