"""文件名模式匹配工具。"""

import glob as _glob
from pathlib import Path

from agent_loop.tools.base import Tool


class GlobTool(Tool):
    name = "glob"
    description = "Find files matching a glob pattern."
    input_schema = {
        "type": "object",
        "properties": {
            "pattern": {
                "type": "string",
                "description": "Glob pattern (e.g. '**/*.py', 'src/*.ts').",
            },
        },
        "required": ["pattern"],
    }

    def __init__(self, workspace: Path | None = None):
        self._workspace = workspace or Path.cwd()

    def execute(self, pattern: str, **kwargs) -> str:
        try:
            results = []
            for match in _glob.glob(pattern, root_dir=str(self._workspace)):
                if (self._workspace / match).resolve().is_relative_to(self._workspace):
                    results.append(match)
            return "\n".join(results) if results else "(no matches)"
        except Exception as e:
            return f"Error: {e}"
