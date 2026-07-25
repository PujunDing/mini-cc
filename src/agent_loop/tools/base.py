"""Tool 基类与 ToolRegistry 注册表。

每个工具自描述其 name / description / input_schema（JSON Schema 格式），
ToolRegistry 统一管理所有已注册工具的 schema 导出和执行分发。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolResult:
    """工具执行结果。"""
    output: str
    tool_use_id: str | None = None


class Tool(ABC):
    """工具基类。子类必须提供 name / description / input_schema 并实现 execute。"""

    name: str
    description: str
    input_schema: dict[str, Any]

    @abstractmethod
    def execute(self, **kwargs) -> str:
        """执行工具，返回字符串结果。"""
        ...

    def to_definition(self) -> dict[str, Any]:
        """导出为 Anthropic API 格式的 tool definition。"""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


class ToolRegistry:
    """工具注册表。

    用法:
        registry = ToolRegistry()
        registry.register(BashTool())
        definitions = registry.get_definitions()   # → 传给 LLM
        result = registry.execute("bash", command="ls")
    """

    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def get_definitions(self) -> list[dict[str, Any]]:
        return [t.to_definition() for t in self._tools.values()]

    def execute(self, tool_name: str, **params) -> str:
        """执行指定工具。第一个参数名为 tool_name 避免与工具自身参数冲突。"""
        tool = self._tools.get(tool_name)
        if tool is None:
            return f"Error: Unknown tool '{tool_name}'"
        return tool.execute(**params)
