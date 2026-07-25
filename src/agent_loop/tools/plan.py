"""计划管理工具 —— 将任务计划落盘为 Markdown 文件。

模型调用 plan 工具时传入计划名称和完整任务列表，
工具将其格式化为 Markdown 写入 workspace/.plan/{name}.md，
同时终端打印带状态图标的任务表。
"""

from datetime import date
from pathlib import Path

from agent_loop.tools.base import Tool

_STATUS_ICONS = {
    "pending":     " ",
    "in_progress": "\033[36m▸\033[0m",
    "completed":   "\033[32m✓\033[0m",
}

_MD_CHECKBOX = {
    "pending":     "[ ]",
    "in_progress": "[▸]",
    "completed":   "[✓]",
}

_VALID_STATUSES = {"pending", "in_progress", "completed"}


def _validate_todos(todos) -> tuple[list[dict] | None, str | None]:
    """验证并标准化 todos 参数。"""
    if not isinstance(todos, list):
        return None, "Error: todos must be a list"
    for i, t in enumerate(todos):
        if not isinstance(t, dict):
            return None, f"Error: todos[{i}] must be an object"
        if "content" not in t or "status" not in t:
            return None, f"Error: todos[{i}] missing 'content' or 'status'"
        if t["status"] not in _VALID_STATUSES:
            return None, (
                f"Error: todos[{i}] has invalid status '{t['status']}'. "
                f"Must be: pending, in_progress, or completed."
            )
    return todos, None


class PlanTool(Tool):
    name = "plan"
    description = (
        "Create and manage a task plan saved as a Markdown file in "
        "workspace/.plan/. Pass todos to write/update, omit to read current plan. "
        "Always pass the FULL updated task list, not just changes."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": "Plan name (saved as name.md, e.g. 'login' → login.md).",
            },
            "todos": {
                "type": "array",
                "description": "Full task list to write. Omit to read existing plan.",
                "items": {
                    "type": "object",
                    "properties": {
                        "content": {"type": "string"},
                        "status": {
                            "type": "string",
                            "enum": ["pending", "in_progress", "completed"],
                        },
                    },
                    "required": ["content", "status"],
                },
            },
        },
        "required": ["name"],
    }

    def __init__(self, workspace: Path | None = None):
        self._workspace = workspace or Path.cwd()

    @property
    def plan_dir(self) -> Path:
        return self._workspace / ".plan"

    def execute(self, name: str, todos: list | None = None, **kwargs) -> str:
        """执行 plan 工具。

        Args:
            name: 计划名称。
            todos: 完整任务列表。省略则读取已有计划。
        """
        self.plan_dir.mkdir(parents=True, exist_ok=True)
        plan_file = self.plan_dir / f"{name}.md"

        # ── 读取模式：未传 todos，返回已有计划 ──
        if todos is None:
            if plan_file.exists():
                content = plan_file.read_text(encoding="utf-8")
                print(f"\033[90m[plan] reading {plan_file}\033[0m")
                return content
            return f"No existing plan '{name}'. Use plan with todos to create one."

        # ── 写入模式 ──
        valid_todos, error = _validate_todos(todos)
        if error:
            return error

        # 生成 Markdown 并写入
        md = self._render_markdown(name, valid_todos)
        plan_file.write_text(md, encoding="utf-8")

        # 终端打印
        self._print_summary(valid_todos)

        done = sum(1 for t in valid_todos if t["status"] == "completed")
        return (
            f"Plan '{name}' saved to .plan/{name}.md "
            f"({done}/{len(valid_todos)} tasks done)"
        )

    def _render_markdown(self, name: str, todos: list[dict]) -> str:
        lines = [
            f"# Plan: {name}",
            "",
            f"> Created: {date.today()}",
            "",
        ]
        for t in todos:
            cb = _MD_CHECKBOX.get(t["status"], "[ ]")
            lines.append(f"- {cb} {t['content']}")
        lines.append("")
        return "\n".join(lines)

    def _print_summary(self, todos: list[dict]) -> None:
        try:
            print("\033[33m## Tasks\033[0m")
            for t in todos:
                icon = _STATUS_ICONS.get(t["status"], "  ")
                line = f"  [{icon}] {t['content']}"
                try:
                    print(line)
                except UnicodeEncodeError:
                    # Windows GBK 终端回退为 ASCII
                    fallback = {"pending": "[ ]", "in_progress": "[>]", "completed": "[x]"}[t["status"]]
                    print(f"  {fallback} {t['content']}")
        except UnicodeEncodeError:
            # 整个 print 都失败，回退纯文本
            for t in todos:
                print(f"  [{t['status']}] {t['content']}")
