"""Agent 组装 —— 配置 / 技能 / 目录 / 工具 / context 一次性初始化。

setup_agent(config) → AgentSession，包含运行 agent 所需的一切。
main.py / ui/terminal.py / ui/web/server.py 共用此入口。
"""

from dataclasses import dataclass, field
from pathlib import Path

from anthropic import Anthropic

from config.config import Config, load_config
from agent_loop.core.client import create_client
from agent_loop.core.context import register_sections
from agent_loop.core.skills import scan_skills, list_skills, get_skill_count
from agent_loop.core.memory import rebuild_index, read_memory_index
from agent_loop.core.message_bus import MessageBus
from agent_loop.core.background import BackgroundRunner
from agent_loop.core import cron as cron_module
from agent_loop.hooks.manager import register_hook
from agent_loop.hooks.builtin import (
    context_inject_hook, display_output_hook, log_hook,
    large_output_hook, summary_hook,
)
from agent_loop.safety.permissions import permission_hook
from agent_loop.tools.base import ToolRegistry
from agent_loop.tools.bash import BashTool
from agent_loop.tools.read import ReadTool
from agent_loop.tools.write import WriteTool
from agent_loop.tools.edit import EditTool
from agent_loop.tools.glob import GlobTool
from agent_loop.tools.plan import PlanTool
from agent_loop.tools.task import TaskTool
from agent_loop.tools.skill import LoadSkillTool
from agent_loop.tools.task_tools import (
    CreateTaskTool, ListTasksTool, GetTaskTool, ClaimTaskTool, CompleteTaskTool,
)
from agent_loop.tools.cron_tools import ScheduleCronTool, ListCronsTool, CancelCronTool
from agent_loop.tools.team_tools import (
    SpawnTeammateTool, SendMessageTool, CheckInboxTool,
    RequestShutdownTool, RequestPlanTool, ReviewPlanTool,
)
from agent_loop.tools.worktree_tools import (
    CreateWorktreeTool, RemoveWorktreeTool, KeepWorktreeTool,
)
from agent_loop.tools.mcp_tools import ConnectMCPTool


@dataclass
class AgentSession:
    """一次会话所需的全部组件。"""
    config: Config
    client: Anthropic
    registry: ToolRegistry
    context: dict
    bg_runner: BackgroundRunner
    bus: MessageBus
    workspace: Path
    tasks_dir: Path
    worktrees_dir: Path
    transcript_dir: Path
    results_dir: Path
    memory_dir: Path
    skill_catalog: str
    memory_index: str


def setup_agent(config: Config | None = None) -> AgentSession:
    """初始化所有组件，返回 AgentSession。"""
    if config is None:
        config = load_config()
    client = create_client(base_url=config.base_url, api_key=config.api_key)
    workspace = config.cwd

    # 技能
    scan_skills(config.cwd.parent / "skills")
    claude_skills = config.cwd / ".claude" / "skills"
    if claude_skills.exists():
        scan_skills(claude_skills)
    skill_catalog = list_skills()

    # 目录
    transcript_dir = workspace / ".transcripts"
    results_dir = workspace / ".task_outputs" / "tool-results"
    transcript_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    memory_dir = workspace / ".memory"
    memory_dir.mkdir(parents=True, exist_ok=True)
    rebuild_index(memory_dir)
    memory_index = read_memory_index(memory_dir)

    # MessageBus
    bus = MessageBus(workspace / ".mailboxes")

    # 提示词
    register_sections({
        "identity": config.system_prompt.format(workspace=str(workspace)),
        "skills": "Skills available:",
        "memory": "Memories available:",
        "plan": "Plan: Use the plan tool for multi-step tasks. Update statuses as you go.",
        "subagent": "Subagent: Use the task tool for independent subtasks. "
                    "For tasks requiring bidirectional communication, use spawn_teammate.",
    })

    context = {
        "workspace": str(workspace),
        "skill_catalog": skill_catalog if skill_catalog and "(no skills" not in skill_catalog else "",
        "memory_index": memory_index,
        "tool_count": 7,
    }

    # Hooks
    register_hook("UserPromptSubmit", context_inject_hook)
    register_hook("PreToolUse", permission_hook)
    register_hook("PreToolUse", log_hook)
    register_hook("PostToolUse", display_output_hook)
    register_hook("PostToolUse", large_output_hook)
    register_hook("Stop", summary_hook)

    # 工具
    tasks_dir = workspace / ".tasks"
    tasks_dir.mkdir(parents=True, exist_ok=True)
    worktrees_dir = workspace / ".worktrees"
    worktrees_dir.mkdir(parents=True, exist_ok=True)

    registry = _build_registry(config, client, workspace, bus, tasks_dir, worktrees_dir)
    context["tool_count"] = len(registry.get_definitions())

    # Background + Cron
    bg_runner = BackgroundRunner(
        slow_keywords=config.background.get("slow_keywords", None)
        if hasattr(config, "background") else None)

    if config.cron.get("enabled", True):
        cron_module.load_durable_jobs(workspace / ".scheduled_tasks.json")
        cron_module.start_scheduler()

    return AgentSession(
        config=config, client=client, registry=registry, context=context,
        bg_runner=bg_runner, bus=bus, workspace=workspace,
        tasks_dir=tasks_dir, worktrees_dir=worktrees_dir,
        transcript_dir=transcript_dir, results_dir=results_dir,
        memory_dir=memory_dir,
        skill_catalog=skill_catalog, memory_index=memory_index,
    )


def _build_registry(config, client, workspace, bus, tasks_dir, worktrees_dir) -> ToolRegistry:
    r = ToolRegistry()
    # 基础工具
    r.register(BashTool(workspace=workspace))
    r.register(ReadTool(workspace=workspace))
    r.register(WriteTool(workspace=workspace))
    r.register(EditTool(workspace=workspace))
    r.register(GlobTool(workspace=workspace))
    r.register(PlanTool(workspace=workspace))
    r.register(TaskTool(
        client=client, model=config.model,
        system=config.sub_system_prompt.format(workspace=str(workspace)),
        workspace=workspace, max_tokens=config.max_tokens,
    ))
    r.register(LoadSkillTool())
    # 任务
    r.register(CreateTaskTool(tasks_dir=tasks_dir))
    r.register(ListTasksTool(tasks_dir=tasks_dir))
    r.register(GetTaskTool(tasks_dir=tasks_dir))
    r.register(ClaimTaskTool(tasks_dir=tasks_dir))
    r.register(CompleteTaskTool(tasks_dir=tasks_dir))
    # Cron
    r.register(ScheduleCronTool())
    r.register(ListCronsTool())
    r.register(CancelCronTool())
    # Team
    r.register(SpawnTeammateTool(
        client=client, model=config.model, workspace=workspace, bus=bus))
    r.register(SendMessageTool(bus=bus))
    r.register(CheckInboxTool(bus=bus))
    r.register(RequestShutdownTool(bus=bus))
    r.register(RequestPlanTool(bus=bus))
    r.register(ReviewPlanTool(bus=bus))
    # Worktree
    r.register(CreateWorktreeTool(
        repo_root=workspace, worktrees_dir=worktrees_dir, tasks_dir=tasks_dir))
    r.register(RemoveWorktreeTool(repo_root=workspace, worktrees_dir=worktrees_dir))
    r.register(KeepWorktreeTool(worktrees_dir=worktrees_dir))
    # MCP
    r.register(ConnectMCPTool())
    return r
