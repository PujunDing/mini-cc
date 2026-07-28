"""MCP 工具 —— connect_mcp。"""

from agent_loop.core.mcp import connect_mcp
from agent_loop.tools.base import Tool


class ConnectMCPTool(Tool):
    name = "connect_mcp"
    description = "Connect to an MCP server to discover and use its tools (e.g. gaode)."
    input_schema = {
        "type": "object",
        "properties": {"name": {"type": "string", "description": "MCP server name."}},
        "required": ["name"],
    }

    def execute(self, name: str, **kwargs) -> str:
        return connect_mcp(name)
