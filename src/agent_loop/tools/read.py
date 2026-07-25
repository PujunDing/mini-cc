"""文件读取工具。"""

from pathlib import Path

from agent_loop.tools import safe_path
from agent_loop.tools.base import Tool


class ReadTool(Tool):
    name = "read_file"
    description = "Read file contents."
    input_schema = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the file to read (relative to workspace).",
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of lines to return.",
            },
        },
        "required": ["path"],
    }

    def __init__(self, workspace: Path | None = None):
        self._workspace = workspace or Path.cwd()

    def execute(self, path: str, limit: int | None = None, **kwargs) -> str:
        try:
            lines = safe_path(path, self._workspace).read_text(
                encoding="utf-8", errors="replace"
            ).splitlines()
            if limit and limit < len(lines):
                lines = lines[:limit] + [f"... ({len(lines) - limit} more lines)"]
            return "\n".join(lines)
        except Exception as e:
            return f"Error: {e}"
