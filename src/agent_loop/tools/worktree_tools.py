"""Worktree 工具 —— create / remove / keep。"""

from pathlib import Path

from agent_loop.core import worktree as wt
from agent_loop.core.task_system import bind_task_to_worktree
from agent_loop.tools.base import Tool


class CreateWorktreeTool(Tool):
    name = "create_worktree"
    description = "Create an isolated git worktree with its own branch."
    input_schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Worktree name."},
            "task_id": {"type": "string", "description": "Optional task ID to bind."},
        },
        "required": ["name"],
    }

    def __init__(self, repo_root: Path, worktrees_dir: Path, tasks_dir: Path):
        self._repo = repo_root
        self._wtdir = worktrees_dir
        self._tdir = tasks_dir

    def execute(self, name: str, task_id: str = "", **kwargs) -> str:
        bind = None
        if task_id:
            bind = lambda tid, wn: bind_task_to_worktree(tid, self._tdir, wn)
        return wt.create_worktree(name, self._repo, self._wtdir, task_id, bind)


class RemoveWorktreeTool(Tool):
    name = "remove_worktree"
    description = "Remove a worktree. Refuses if uncommitted changes unless discard_changes=true."
    input_schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "discard_changes": {"type": "boolean"},
        },
        "required": ["name"],
    }

    def __init__(self, repo_root: Path, worktrees_dir: Path):
        self._repo = repo_root
        self._wtdir = worktrees_dir

    def execute(self, name: str, discard_changes: bool = False, **kwargs) -> str:
        return wt.remove_worktree(name, self._repo, self._wtdir, discard_changes)


class KeepWorktreeTool(Tool):
    name = "keep_worktree"
    description = "Keep a worktree for manual review."
    input_schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    }

    def __init__(self, worktrees_dir: Path):
        self._wtdir = worktrees_dir

    def execute(self, name: str, **kwargs) -> str:
        return wt.keep_worktree(name, self._wtdir)
