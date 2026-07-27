"""Bash 工具 —— 执行 shell 命令。"""

import os
import subprocess
from pathlib import Path

from agent_loop.tools.base import Tool

# 危险命令拦截列表（Phase 3 将迁移至 safety/sandbox.py）
_DANGEROUS_PATTERNS = [
    "rm -rf /",
    "sudo ",
    "shutdown",
    "reboot",
    "> /dev/",
]


class BashTool(Tool):
    name = "bash"
    description = "Run a shell command."
    input_schema = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The shell command to execute.",
            }
        },
        "required": ["command"],
    }

    def __init__(self, workspace: Path | None = None):
        self._workspace = workspace or Path.cwd()

    @property
    def workspace(self) -> Path:
        return self._workspace

    @workspace.setter
    def workspace(self, path: Path) -> None:
        self._workspace = path

    def execute(self, command: str, **kwargs) -> str:
        # 危险命令拦截
        for pattern in _DANGEROUS_PATTERNS:
            if pattern in command:
                return f"Error: Dangerous command blocked (matched: '{pattern}')"

        # 确保子进程使用当前 conda/py310 环境的 python/pip
        env = os.environ.copy()
        # 当前进程的 sys.executable 就是 py310 的 python，取其 Scripts 目录
        scripts_dir = os.path.dirname(os.__file__).replace("lib", "Scripts")
        bin_dir = os.path.dirname(os.__file__).replace("lib", "")
        # 把 py310 的 bin + Scripts 提到 PATH 最前面
        path_parts = env.get("PATH", "").split(os.pathsep)
        for d in [scripts_dir, bin_dir]:
            if d in path_parts:
                path_parts.remove(d)
            path_parts.insert(0, d)
        env["PATH"] = os.pathsep.join(path_parts)

        try:
            r = subprocess.run(
                command,
                shell=True,
                cwd=str(self._workspace),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
                env=env,
            )
            out = ((r.stdout or "") + (r.stderr or "")).strip()
            return out[:50000] if out else "(no output)"
        except subprocess.TimeoutExpired:
            return "Error: Timeout (120s)"
        except (FileNotFoundError, OSError) as e:
            return f"Error: {e}"
