#!/usr/bin/env python3
"""mini-cc CLI 入口 —— 事件驱动 REPL。

用法:
    cd mini-cc/src
    python main.py
"""

import os
import queue
import sys
import threading
import time

# 将 src/ 自身加入路径，确保绝对导入正常工作
_src_dir = os.path.dirname(os.path.abspath(__file__))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

# macOS libedit 中文退格修复
try:
    import readline
    readline.parse_and_bind("set bind-tty-special-chars off")
    readline.parse_and_bind("set input-meta on")
    readline.parse_and_bind("set output-meta on")
    readline.parse_and_bind("set convert-meta off")
except ImportError:
    pass

from config.config import load_config
from agent_loop.core.client import create_client
from agent_loop.core.context import get_system_prompt, register_sections
from agent_loop.core.loop import agent_loop
from agent_loop.core.skills import scan_skills, list_skills, get_skill_count
from agent_loop.core.memory import rebuild_index, read_memory_index
from agent_loop.core.message_bus import MessageBus
from agent_loop.hooks.manager import register_hook, trigger_hooks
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
    consume_lead_inbox,
)
from agent_loop.tools.worktree_tools import (
    CreateWorktreeTool, RemoveWorktreeTool, KeepWorktreeTool,
)
from agent_loop.tools.mcp_tools import ConnectMCPTool
from agent_loop.core import worktree as wt_module
from agent_loop.core.background import BackgroundRunner
from agent_loop.core import cron as cron_module


def main():
    config = load_config()
    client = create_client(base_url=config.base_url, api_key=config.api_key)

    # ── 技能 ──
    skills_dir = config.cwd.parent / "skills"
    scan_skills(skills_dir)
    # 也扫描 workspace/.claude/skills/
    claude_skills_dir = config.cwd / ".claude" / "skills"
    if claude_skills_dir.exists():
        scan_skills(claude_skills_dir)
    skill_catalog = list_skills()

    # ── 目录 ──
    transcript_dir = config.cwd / ".transcripts"
    results_dir = config.cwd / ".task_outputs" / "tool-results"
    transcript_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    memory_dir = config.cwd / ".memory"
    memory_dir.mkdir(parents=True, exist_ok=True)
    rebuild_index(memory_dir)
    memory_index = read_memory_index(memory_dir)

    # ── MessageBus ──
    bus = MessageBus(config.cwd / ".mailboxes")

    # ── 提示词片段 ──
    register_sections({
        "identity": config.system_prompt.format(workspace=str(config.cwd)),
        "skills": "Skills available:",
        "memory": "Memories available:",
        "plan": "Plan: Use the plan tool for multi-step tasks. Update statuses as you go.",
        "subagent": "Subagent: Use the task tool for independent subtasks. "
                    "For tasks requiring bidirectional communication, use spawn_teammate.",
    })

    context = {
        "workspace": str(config.cwd),
        "skill_catalog": skill_catalog if skill_catalog and "(no skills" not in skill_catalog else "",
        "memory_index": memory_index,
        "tool_count": 7,
    }

    # ── Hooks ──
    register_hook("UserPromptSubmit", context_inject_hook)
    register_hook("PreToolUse", permission_hook)
    register_hook("PreToolUse", log_hook)
    register_hook("PostToolUse", display_output_hook)
    register_hook("PostToolUse", large_output_hook)
    register_hook("Stop", summary_hook)

    # ── 工具注册 ──
    workspace = config.cwd
    registry = ToolRegistry()
    registry.register(BashTool(workspace=workspace))
    registry.register(ReadTool(workspace=workspace))
    registry.register(WriteTool(workspace=workspace))
    registry.register(EditTool(workspace=workspace))
    registry.register(GlobTool(workspace=workspace))
    registry.register(PlanTool(workspace=workspace))
    registry.register(TaskTool(
        client=client, model=config.model,
        system=config.sub_system_prompt.format(workspace=str(workspace)),
        workspace=workspace, max_tokens=config.max_tokens,
    ))
    registry.register(LoadSkillTool())
    tasks_dir = config.cwd / ".tasks"
    tasks_dir.mkdir(parents=True, exist_ok=True)
    registry.register(CreateTaskTool(tasks_dir=tasks_dir))
    registry.register(ListTasksTool(tasks_dir=tasks_dir))
    registry.register(GetTaskTool(tasks_dir=tasks_dir))
    registry.register(ClaimTaskTool(tasks_dir=tasks_dir))
    registry.register(CompleteTaskTool(tasks_dir=tasks_dir))
    registry.register(ScheduleCronTool())
    registry.register(ListCronsTool())
    registry.register(CancelCronTool())
    registry.register(SpawnTeammateTool(
        client=client, model=config.model, workspace=workspace, bus=bus))
    registry.register(SendMessageTool(bus=bus))
    registry.register(CheckInboxTool(bus=bus))
    registry.register(RequestShutdownTool(bus=bus))
    registry.register(RequestPlanTool(bus=bus))
    registry.register(ReviewPlanTool(bus=bus))
    # Worktree 工具
    worktrees_dir = config.cwd / ".worktrees"
    worktrees_dir.mkdir(parents=True, exist_ok=True)
    registry.register(CreateWorktreeTool(
        repo_root=config.cwd, worktrees_dir=worktrees_dir, tasks_dir=tasks_dir))
    registry.register(RemoveWorktreeTool(
        repo_root=config.cwd, worktrees_dir=worktrees_dir))
    registry.register(KeepWorktreeTool(worktrees_dir=worktrees_dir))
    # MCP 工具
    registry.register(ConnectMCPTool())

    context["tool_count"] = len(registry.get_definitions())

    # ── Background + Cron ──
    bg_runner = BackgroundRunner(
        slow_keywords=config.background.get("slow_keywords", None)
        if hasattr(config, "background") else None)

    if config.cron.get("enabled", True):
        cron_module.load_durable_jobs(config.cwd / ".scheduled_tasks.json")
        cron_module.start_scheduler()

    # ── 共享的 agent_loop 调用包装 ──
    def run_agent_turn():
        agent_loop(
            client=client, model=config.model, context=context,
            messages=history, registry=registry, max_tokens=config.max_tokens,
            transcript_dir=transcript_dir, results_dir=results_dir,
            memory_dir=memory_dir,
            context_limit=config.compaction.get("context_limit", 50000),
            keep_recent=config.compaction.get("keep_recent", 3),
            persist_threshold=config.compaction.get("persist_threshold", 30000),
            max_messages=config.compaction.get("max_messages", 50),
            max_reactive_retries=config.compaction.get("max_reactive_retries", 1),
            cache_ttl_seconds=config.compaction.get("cache_ttl_seconds", 300),
            consolidate_threshold=config.memory.get("consolidate_threshold", 10),
            recovery=config.recovery,
            background_runner=bg_runner,
        )

    # ── 启动信息 ──
    print("mini-cc: Agent Loop (event-driven)")
    print(f"  model   : {config.model}")
    print(f"  cwd     : {config.cwd}")
    print(f"  tools   : {context['tool_count']} registered")
    print(f"  skills  : {get_skill_count()} loaded")
    print(f"  memories: {len(read_memory_index(memory_dir).splitlines()) if memory_index else 0} indexed")
    print("输入问题，回车发送。输入 q 退出。\n")

    history: list[dict] = []

    # ═══════════════════════════════════════════════════════════
    #  事件驱动 REPL
    # ═══════════════════════════════════════════════════════════

    events: queue.Queue = queue.Queue()

    def input_reader():
        """Daemon 线程：非阻塞读取用户输入。"""
        while True:
            try:
                line = input("\033[36mmini-cc >> \033[0m")
            except (EOFError, KeyboardInterrupt):
                events.put(("quit", None))
                return
            events.put(("user", line))

    def inbox_poller():
        """Daemon 线程：每秒检查 teammate 收件箱 + 后台任务 + cron 队列。"""
        while True:
            time.sleep(1)
            if (bus.peek("lead")
                    or bg_runner.has_pending()
                    or cron_module.has_cron_queue()):
                events.put(("wake", None))

    threading.Thread(target=input_reader, daemon=True).start()
    threading.Thread(target=inbox_poller, daemon=True).start()

    # ── 主事件循环 ──
    while True:
        kind, payload = events.get()

        if kind == "quit":
            break

        if kind == "user":
            if payload.strip().lower() in ("q", "exit", ""):
                break
            trigger_hooks("UserPromptSubmit", payload)
            history.append({"role": "user", "content": payload})

        elif kind == "wake":
            parts = []
            # 收 teammate 收件箱（协议路由通过 consume_lead_inbox）
            inbox = consume_lead_inbox(bus, route_protocol=True)
            if inbox:
                lines = [f"From {m['from']}: {m['content'][:200]}" for m in inbox]
                parts.append("[Inbox]\n" + "\n".join(lines))
            # 收后台任务完成通知
            bg = bg_runner.collect()
            parts.extend(bg)
            # 收 cron 触发
            cron_jobs = cron_module.consume_cron_queue()
            for job in cron_jobs:
                parts.append(f"[Scheduled] {job.prompt}")
            if not parts:
                continue
            history.append({"role": "user", "content": "\n".join(parts)})
            print(f"\n\033[33m[wake] {len(inbox)} inbox + {len(bg)} bg "
                  f"+ {len(cron_jobs)} cron -> new turn\033[0m")

        # ── 跑一轮 Agent ──
        run_agent_turn()

        # 打印最新 assistant 文本
        for msg in reversed(history):
            if msg.get("role") == "assistant":
                content = msg.get("content", "")
                if isinstance(content, list):
                    for block in content:
                        t = getattr(block, "type", None) or (
                            block.get("type") if isinstance(block, dict) else None)
                        if t == "text":
                            txt = getattr(block, "text", "") or block.get("text", "")
                            if txt.strip():
                                print(txt)
                elif isinstance(content, str) and content.strip():
                    print(content)
                break
        print()

    print("bye.")


if __name__ == "__main__":
    main()
