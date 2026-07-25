"""子 Agent 调度工具 —— 父 Agent 通过此工具委派子任务。"""

from pathlib import Path

from anthropic import Anthropic

from agent_loop.core.subagent import spawn_subagent
from agent_loop.tools.base import Tool


class TaskTool(Tool):
    name = "task"
    description = (
        "Launch a subagent to handle an independent, self-contained subtask. "
        "Use this when: (1) searching across many files or patterns, "
        "(2) implementing a standalone feature or refactoring multiple files, "
        "(3) performing research that requires reading and summarizing. "
        "The subagent has its own fresh context (bash/read/write/edit/glob) "
        "and returns only a text summary — intermediate output is discarded. "
        "Do NOT use for single-file edits or simple single-command tasks."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "description": {
                "type": "string",
                "description": "Detailed task description for the subagent.",
            },
        },
        "required": ["description"],
    }

    def __init__(
        self,
        client: Anthropic,
        model: str,
        system: str,
        workspace: Path,
        max_turns: int = 30,
        max_tokens: int = 8000,
    ):
        self._client = client
        self._model = model
        self._system = system
        self._workspace = workspace
        self._max_turns = max_turns
        self._max_tokens = max_tokens

    def execute(self, description: str, **kwargs) -> str:
        return spawn_subagent(
            description=description,
            client=self._client,
            model=self._model,
            system=self._system,
            workspace=self._workspace,
            max_turns=self._max_turns,
            max_tokens=self._max_tokens,
        )
