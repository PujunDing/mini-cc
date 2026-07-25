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
from agent_loop.core.context import build_system_prompt
from agent_loop.core.loop import agent_loop
from agent_loop.core.skills import scan_skills, list_skills, get_skill_count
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

    # 构建 system prompt（模板 + skill catalog）
    system = build_system_prompt(config.system_prompt, str(config.cwd), skill_catalog)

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
        system=build_system_prompt(config.sub_system_prompt, str(workspace)),
        workspace=workspace,
        max_tokens=config.max_tokens,
    ))
    registry.register(LoadSkillTool())

    print("mini-cc: Agent Loop")
    print(f"  model  : {config.model}")
    print(f"  cwd    : {config.cwd}")
    print(f"  tools  : {len(registry.get_definitions())} registered")
    print(f"  skills : {get_skill_count()} loaded")
    print("输入问题，回车发送。输入 q 退出。\n")

    history = []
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

            # 启动 agent 循环（上下文压缩 + 流式输出）
            comp = config.compaction
            agent_loop(
                client=client,
                model=config.model,
                system=system,
                messages=history,
                registry=registry,
                max_tokens=config.max_tokens,
                transcript_dir=transcript_dir,
                results_dir=results_dir,
                context_limit=comp.get("context_limit", 50000),
                keep_recent=comp.get("keep_recent", 3),
                persist_threshold=comp.get("persist_threshold", 30000),
                max_messages=comp.get("max_messages", 50),
                max_reactive_retries=comp.get("max_reactive_retries", 1),
            )
    finally:
        print("bye.")


if __name__ == "__main__":
    main()
