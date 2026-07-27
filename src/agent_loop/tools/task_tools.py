"""任务管理工具 —— create / list / get / claim / complete。"""

from pathlib import Path

from agent_loop.core import task_system as ts
from agent_loop.tools.base import Tool


class CreateTaskTool(Tool):
    name = "create_task"
    description = "Create a new task with optional blockedBy dependencies."
    input_schema = {
        "type": "object",
        "properties": {
            "subject": {"type": "string", "description": "Short task title."},
            "description": {"type": "string", "description": "Detailed description."},
            "blockedBy": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Task IDs this task depends on.",
            },
        },
        "required": ["subject"],
    }

    def __init__(self, tasks_dir: Path):
        self._dir = tasks_dir

    def execute(self, subject: str, description: str = "",
                blockedBy: list[str] | None = None, **kwargs) -> str:
        task = ts.create_task(subject, self._dir,
                              description=description, blockedBy=blockedBy)
        deps = f" (blockedBy: {', '.join(blockedBy)})" if blockedBy else ""
        return f"Created {task.id}: {task.subject}{deps}"


class ListTasksTool(Tool):
    name = "list_tasks"
    description = "List all tasks with status, owner, and dependencies."
    input_schema = {
        "type": "object", "properties": {}, "required": [],
    }

    def __init__(self, tasks_dir: Path):
        self._dir = tasks_dir

    def execute(self, **kwargs) -> str:
        tasks = ts.list_tasks(self._dir)
        if not tasks:
            return "No tasks. Use create_task to add some."
        icons = {"pending": "○", "in_progress": "●", "completed": "✓"}
        lines = []
        for t in tasks:
            icon = icons.get(t.status, "?")
            deps = f" (blockedBy: {', '.join(t.blockedBy)})" if t.blockedBy else ""
            owner = f" [{t.owner}]" if t.owner else ""
            lines.append(
                f"  {icon} {t.id}: {t.subject} [{t.status}]{owner}{deps}")
        return "\n".join(lines)


class GetTaskTool(Tool):
    name = "get_task"
    description = "Get full details of a specific task by ID."
    input_schema = {
        "type": "object",
        "properties": {"task_id": {"type": "string"}},
        "required": ["task_id"],
    }

    def __init__(self, tasks_dir: Path):
        self._dir = tasks_dir

    def execute(self, task_id: str, **kwargs) -> str:
        import json
        from dataclasses import asdict
        try:
            task = ts.load_task(task_id, self._dir)
            return json.dumps(asdict(task), indent=2)
        except FileNotFoundError:
            return f"Error: Task {task_id} not found"


class ClaimTaskTool(Tool):
    name = "claim_task"
    description = "Claim a pending task. Sets owner, changes status to in_progress."
    input_schema = {
        "type": "object",
        "properties": {"task_id": {"type": "string"}},
        "required": ["task_id"],
    }

    def __init__(self, tasks_dir: Path):
        self._dir = tasks_dir

    def execute(self, task_id: str, **kwargs) -> str:
        return ts.claim_task(task_id, self._dir)


class CompleteTaskTool(Tool):
    name = "complete_task"
    description = "Complete an in-progress task. Reports unblocked downstream tasks."
    input_schema = {
        "type": "object",
        "properties": {"task_id": {"type": "string"}},
        "required": ["task_id"],
    }

    def __init__(self, tasks_dir: Path):
        self._dir = tasks_dir

    def execute(self, task_id: str, **kwargs) -> str:
        return ts.complete_task(task_id, self._dir)
