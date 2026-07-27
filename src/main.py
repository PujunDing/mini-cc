#!/usr/bin/env python3
"""mini-cc CLI 入口。

用法:
    cd mini-cc/src
    python main.py
"""

import os
import sys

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
from agent_loop.hooks.manager import register_hook, trigger_hooks
from agent_loop.hooks.builtin import (
    context_inject_hook,
    display_output_hook,
    log_hook,
    large_output_hook,
    summary_hook,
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
from agent_loop.core.background import BackgroundRunner
from agent_loop.core import cron as cron_module
from agent_loop.tools.cron_tools import (
    ScheduleCronTool, ListCronsTool, CancelCronTool,
)


def main():
    config = load_config()

    # 创建 LLM 客户端
    client = create_client(base_url=config.base_url, api_key=config.api_key)

    # ── 扫描项目级技能 ──
    skills_dir = config.cwd.parent / "skills"
    scan_skills(skills_dir)
    skill_catalog = list_skills()

    # ── 压缩相关目录（workspace 下） ──
    transcript_dir = config.cwd / ".transcripts"
    results_dir = config.cwd / ".task_outputs" / "tool-results"
    transcript_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)

    # ── 记忆目录 ──
    memory_dir = config.cwd / ".memory"
    memory_dir.mkdir(parents=True, exist_ok=True)
    rebuild_index(memory_dir)
    memory_index = read_memory_index(memory_dir)

    # ── 注册提示词片段（从 config.json 的模板扩展） ──
    register_sections({
        "identity": config.system_prompt.format(workspace=str(config.cwd)),
        "skills": "Skills available:",
        "memory": "Memories available:",
        "plan": "Plan: Use the plan tool for multi-step tasks. Update statuses as you go.",
        "subagent": "Subagent: Use the task tool for independent subtasks that would clutter context.",
    })

    # ── 构建初始 context ──
    context = {
        "workspace": str(config.cwd),
        "skill_catalog": skill_catalog if skill_catalog and "(no skills" not in skill_catalog else "",
        "memory_index": memory_index,
        "tool_count": 7,  # 将在工具注册后更新
    }

    # ── 注册 6 个 hook ──
    register_hook("UserPromptSubmit", context_inject_hook)
    register_hook("PreToolUse", permission_hook)     # 先注册先执行：权限拦截优先
    register_hook("PreToolUse", log_hook)            # 终端回显
    register_hook("PostToolUse", display_output_hook) # 工具输出回显
    register_hook("PostToolUse", large_output_hook)
    register_hook("Stop", summary_hook)

    # 注册工具
    workspace = config.cwd
    registry = ToolRegistry()
    registry.register(BashTool(workspace=workspace))
    registry.register(ReadTool(workspace=workspace))
    registry.register(WriteTool(workspace=workspace))
    registry.register(EditTool(workspace=workspace))
    registry.register(GlobTool(workspace=workspace))
    registry.register(PlanTool(workspace=workspace))
    registry.register(TaskTool(
        client=client,
        model=config.model,
        system=config.sub_system_prompt.format(workspace=str(workspace)),
        workspace=workspace,
        max_tokens=config.max_tokens,
    ))
    registry.register(LoadSkillTool())
    # 任务管理工具
    tasks_dir = config.cwd / ".tasks"
    tasks_dir.mkdir(parents=True, exist_ok=True)
    registry.register(CreateTaskTool(tasks_dir=tasks_dir))
    registry.register(ListTasksTool(tasks_dir=tasks_dir))
    registry.register(GetTaskTool(tasks_dir=tasks_dir))
    registry.register(ClaimTaskTool(tasks_dir=tasks_dir))
    registry.register(CompleteTaskTool(tasks_dir=tasks_dir))
    # Cron 工具
    registry.register(ScheduleCronTool())
    registry.register(ListCronsTool())
    registry.register(CancelCronTool())

    # 后台任务运行器
    bg_runner = BackgroundRunner(
        slow_keywords=config.background.get("slow_keywords", None)
        if hasattr(config, "background") else None)

    # ── Cron 调度器 ──
    if config.cron.get("enabled", True):
        cron_module.load_durable_jobs(config.cwd / ".scheduled_tasks.json")
        cron_module.start_scheduler()
        cron_module.start_queue_processor()

    print("mini-cc: Agent Loop")
    print(f"  model   : {config.model}")
    print(f"  cwd     : {config.cwd}")
    print(f"  tools   : {len(registry.get_definitions())} registered")
    print(f"  skills  : {get_skill_count()} loaded")
    print(f"  memories: {len(read_memory_index(memory_dir).splitlines()) if memory_index else 0} indexed")
    print("输入问题，回车发送。输入 q 退出。\n")

    history: list[dict] = []

    # Cron queue processor 使用的 agent_loop 包装器（无用户输入，只处理计划任务）
    def _cron_agent_fn():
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

    cron_module.set_agent_context(_cron_agent_fn, history)

    try:
        while True:
            try:
                query = input("\033[36mmini-cc >> \033[0m")
            except (EOFError, KeyboardInterrupt):
                break

            if query.strip().lower() in ("q", "exit", ""):
                break

            # UserPromptSubmit hook
            trigger_hooks("UserPromptSubmit", query)

            # 追加用户消息
            history.append({"role": "user", "content": query})

            # 获取 agent_lock（与 cron queue processor 互斥）
            cron_module._get_agent_lock().acquire()
            try:
                _cron_agent_fn()
            finally:
                cron_module._get_agent_lock().release()
    finally:
        print("bye.")


if __name__ == "__main__":
    main()
