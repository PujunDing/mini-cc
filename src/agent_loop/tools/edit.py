"""文件编辑工具 —— 精确字符串替换。"""

from pathlib import Path

from agent_loop.tools import safe_path
from agent_loop.tools.base import Tool


class EditTool(Tool):
    name = "edit_file"
    description = "Replace exact text in a file once."
    input_schema = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the file to edit (relative to workspace).",
            },
            "old_text": {
                "type": "string",
                "description": "Exact text to find and replace.",
            },
            "new_text": {
                "type": "string",
                "description": "Text to replace with.",
            },
        },
        "required": ["path", "old_text", "new_text"],
    }

    def __init__(self, workspace: Path | None = None):
        self._workspace = workspace or Path.cwd()

    def execute(self, path: str, old_text: str, new_text: str, **kwargs) -> str:
        try:
            file_path = safe_path(path, self._workspace)
            text = file_path.read_text(encoding="utf-8")
            if old_text not in text:
                return f"Error: text not found in {path}"
            file_path.write_text(text.replace(old_text, new_text, 1), encoding="utf-8")
            return f"Edited {path}"
        except Exception as e:
            return f"Error: {e}"
