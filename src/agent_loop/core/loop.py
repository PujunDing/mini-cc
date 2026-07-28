"""Agent 主循环 —— 整个 mini-cc 的核心。

模式:
    记忆注入 → L3→L1→L2→[L4 check] 压缩管线
        ↓
    LLM (流式 SSE)
        ↓
    PreToolUse hooks → execute → PostToolUse hooks → loop
    (end_turn 时提取记忆 + 合并)

所有扩展逻辑（记忆、压缩、权限、日志、告警、统计）均通过独立模块注入，
loop 本身只负责编排调用顺序。
"""

import copy
import time
from pathlib import Path

from anthropic import Anthropic

from agent_loop.core.compact import (
    _sanitize_pairs,
    estimate_size,
    snip_compact,
    micro_compact,
    tool_result_budget,
    compact_history,
    reactive_compact,
)
from agent_loop.core.context import get_system_prompt, register_sections
from agent_loop.core.cron import consume_cron_queue
from agent_loop.core.mcp import assemble_tool_pool
from agent_loop.core.recovery import (
    RecoveryState,
    is_prompt_too_long_error,
    retry_delay,
    with_retry,
)
from agent_loop.core.memory import (
    load_memories,
    extract_memories,
    consolidate_memories,
    read_memory_index,
)
from agent_loop.hooks.manager import trigger_hooks
from agent_loop.tools.base import ToolRegistry


def _do_stream(client, model, system, messages, tools, max_tokens):
    """执行一次流式 LLM 调用，返回 get_final_message()。"""
    with client.messages.stream(
        model=model,
        system=system,
        messages=messages,
        tools=tools,
        max_tokens=max_tokens,
    ) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)
        return stream.get_final_message()


def _print_usage(response) -> None:
    """打印本轮 token 用量（输入/输出）。"""
    try:
        u = response.usage
        print(f"\033[90m[token] in: {u.input_tokens:,} | out: {u.output_tokens:,}\033[0m")
    except Exception:
        pass


def agent_loop(
    client: Anthropic,
    model: str,
    context: dict,
    messages: list[dict],
    registry: ToolRegistry,
    max_tokens: int = 8000,
    transcript_dir: Path | None = None,
    results_dir: Path | None = None,
    memory_dir: Path | None = None,
    context_limit: int = 50000,
    keep_recent: int = 3,
    persist_threshold: int = 30000,
    max_messages: int = 50,
    max_reactive_retries: int = 1,
    cache_ttl_seconds: int = 300,
    consolidate_threshold: int = 10,
    recovery: dict | None = None,
    background_runner=None,
):
    """执行 agent 主循环（流式 SSE + 上下文压缩 + 动态 system prompt + 记忆 + 后台任务）。

    Args:
        client: Anthropic 客户端实例。
        model: 模型 ID。
        context: 上下文 dict（workspace/skill_catalog/memory_index 等），
                 每轮工具执行后更新，system prompt 按需重拼。
        messages: 消息列表（会被原地修改）。
        registry: 工具注册表。
        max_tokens: 每次 LLM 调用的最大输出 token 数。
        transcript_dir: 对话存档目录。
        results_dir: 大工具结果落盘目录。
        memory_dir: 记忆目录（None 则禁用记忆系统）。
        context_limit: L4 压缩阈值（字符数）。
        keep_recent: L2 保留的最近 tool_result 数。
        persist_threshold: L3 落盘阈值（字符数）。
        max_messages: L1 裁剪阈值（消息条数）。
        max_reactive_retries: emergency 最大重试次数。
        cache_ttl_seconds: L2 缓存 TTL。
        consolidate_threshold: 记忆合并阈值。
        recovery: 错误恢复配置 dict。
    """
    rec = recovery or {}
    tool_definitions = registry.get_definitions()

    # 组装动态工具池（builtin + MCP）
    def _get_tool_pool():
        mcp_tools, mcp_handlers = assemble_tool_pool(
            tool_definitions,
            {d["name"]: registry for d in tool_definitions})
        return mcp_tools, mcp_handlers
    state = RecoveryState(model=model)
    rounds_since_plan = 0
    reactive_retries = 0
    current_max_tokens = max_tokens

    while True:
        # ── Cron 队列消费：注入定时触发的消息 ──
        for job in consume_cron_queue():
            messages.append({"role": "user", "content": f"[Scheduled] {job.prompt}"})
            print(f"  \033[35m[cron inject] {job.prompt[:50]}\033[0m")

        # ── Inbox 消费：注入 background / teammate 唤醒的消息 ──
        # 由 main.py 的 inbox_poller 在 wake 时先读 inbox 再调 agent_loop；
        # 作为兜底，这里再检查一次（正常不应有残留）。

        # ── 动态 system prompt（context 不变时自动缓存） ──
        system = get_system_prompt(context)

        # ── nag 提醒 ──
        if rounds_since_plan >= 3 and messages:
            messages.append({
                "role": "user",
                "content": "<reminder>Use plan to update your task list.</reminder>",
            })
            rounds_since_plan = 0

        # ① 记忆：压缩前保存完整快照（用于 end_turn 时提取）
        pre_compress = copy.deepcopy(messages)

        # ── 上下文压缩管线 ──
        if results_dir:
            messages[:] = tool_result_budget(messages, persist_threshold=persist_threshold, results_dir=results_dir)
        messages[:] = snip_compact(messages, max_messages=max_messages)
        messages[:] = micro_compact(messages, keep_recent=keep_recent, cache_ttl_seconds=cache_ttl_seconds)

        if estimate_size(messages) > context_limit:
            print("[auto compact]")
            messages[:] = compact_history(messages, client, model, transcript_dir, max_tokens=2000)
            reactive_retries = 0

        # ② 记忆：加载相关记忆，注入到当前 user message（不修改 messages 本身）
        request_messages = messages
        if memory_dir:
            mem_content = load_memories(messages, memory_dir, client, model)
            if mem_content and messages:
                # 找最后一条 user message 注入
                for i in range(len(messages) - 1, -1, -1):
                    if messages[i].get("role") == "user":
                        request_messages = messages.copy()
                        original = messages[i].get("content", "")
                        request_messages[i] = {
                            **messages[i],
                            "content": mem_content + "\n\n" + str(original),
                        }
                        break

        # 压缩后安全校验：确保无 orphaned tool_use
        request_messages[:] = _sanitize_pairs(request_messages)

        # 动态工具池（含 MCP）
        active_tools, mcp_handlers = _get_tool_pool()

        # ── 流式调用 LLM（with_retry 处理 429/529，外层处理 prompt_too_long） ──
        try:
            response = with_retry(
                lambda mt=current_max_tokens, mdl=state.current_model: (
                    _do_stream(client, mdl, system, request_messages, active_tools, mt)
                ),
                state,
                max_retries=rec.get("max_retries", 10),
                base_delay_ms=rec.get("base_delay_ms", 500),
                max_consecutive_529=rec.get("max_consecutive_529", 3),
                fallback_model=rec.get("fallback_model", ""),
            )
            reactive_retries = 0
        except Exception as e:
            # Path 2: prompt_too_long → reactive compact (once)
            if is_prompt_too_long_error(e):
                if not state.has_attempted_reactive_compact:
                    print("[reactive compact]")
                    messages[:] = reactive_compact(messages, client, model, transcript_dir, max_tokens=2000)
                    state.has_attempted_reactive_compact = True
                    continue
                print("  \033[31m[unrecoverable] still too long after compact\033[0m")
                messages.append({"role": "assistant", "content": [
                    {"type": "text", "text": "[Error] Context too large."}]})
                return
            # Unrecoverable
            name = type(e).__name__
            print(f"  \033[31m[unrecoverable] {name}: {str(e)[:100]}\033[0m")
            messages.append({"role": "assistant", "content": [
                {"type": "text", "text": f"[Error] {name}"}]})
            return

        _print_usage(response)

        # ── Path 1: max_tokens → 升级或续写 ──
        if response.stop_reason == "max_tokens":
            if not state.has_escalated:
                current_max_tokens = rec.get("escalated_max_tokens", 64000)
                state.has_escalated = True
                print(f"  \033[33m[max_tokens] escalating to {current_max_tokens}\033[0m")
                continue  # 不保存截断输出，直接重试
            # 64000 仍不够 → continuation
            messages.append({"role": "assistant", "content": response.content})
            if state.recovery_count < rec.get("max_recovery_retries", 3):
                messages.append({
                    "role": "user",
                    "content": "Output token limit hit. Resume directly — "
                               "no apology, no recap. Pick up mid-thought.",
                })
                state.recovery_count += 1
                print(f"  \033[33m[max_tokens] continuation "
                      f"{state.recovery_count}/{rec.get('max_recovery_retries', 3)}\033[0m")
                continue
            print("  \033[31m[max_tokens] recovery limit reached\033[0m")
            return

        messages.append({"role": "assistant", "content": response.content})

        # ── 模型结束本轮 → Stop hooks → 收集后台结果 → 提取记忆 → 退出 ──
        if response.stop_reason != "tool_use":
            print()
            # 离开前最后一次收集后台结果
            if background_runner:
                pending = background_runner.collect()
                if pending:
                    notifications = [{"type": "text", "text": n} for n in pending]
                    messages.append({"role": "user", "content": notifications})
                    # 还有运行中的任务 → 通知模型，再跑一轮
                    with background_runner._lock:
                        running = [bid for bid, t in background_runner.tasks.items()
                                   if t["status"] == "running"]
                    if running:
                        messages.append({"role": "user", "content": (
                            f"[{len(running)} background task(s) still running: "
                            f"{', '.join(running)}. Wrap up or wait.]")})
                        continue
            force = trigger_hooks("Stop", messages)
            if force:
                messages.append({"role": "user", "content": force})
                continue
            # ③ 用压缩前快照提取记忆，然后合并
            if memory_dir:
                extract_memories(pre_compress, memory_dir, client, model)
                consolidate_memories(memory_dir, consolidate_threshold, client, model)
            return

        # ── 执行工具调用 ──
        print()
        called_plan = False
        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue

            tool_name = block.name
            tool_input = block.input

            if tool_name == "compact":
                print("\033[35m[compacting...]\033[0m")
                messages[:] = compact_history(messages, client, model, transcript_dir, max_tokens=2000)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": "[Compacted. Conversation history has been summarized.]",
                    "_timestamp": time.time(),
                })
                break

            blocked = trigger_hooks("PreToolUse", tool_name, tool_input)
            if blocked:
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(blocked),
                    "_timestamp": time.time(),
                })
                continue

            # ── 后台执行判断 ──
            if background_runner and background_runner.is_slow(tool_name, tool_input):
                tool_input["_tool_use_id"] = block.id
                bg_id = background_runner.dispatch(
                    tool_name, tool_input,
                    lambda n, inp: registry.execute(n, **{k: v for k, v in inp.items() if k != "_tool_use_id"}))
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": f"[Background task {bg_id} started] "
                               f"Command: {tool_input.get('command', tool_name)}. "
                               f"Result will be delivered when complete.",
                    "_timestamp": time.time(),
                })
                continue

            # 执行工具（MCP 工具走 mcp_handlers，其余走 registry）
            if tool_name.startswith("mcp__"):
                mcp_fn = mcp_handlers.get(tool_name)
                output = mcp_fn(**tool_input) if mcp_fn else f"Unknown MCP tool: {tool_name}"
            else:
                output = registry.execute(tool_name, **tool_input)

            if tool_name == "connect_mcp":
                # MCP 连接后重建工具池
                pass

            if tool_name == "plan":
                called_plan = True

            trigger_hooks("PostToolUse", tool_name, tool_input, output)

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": output,
                "_timestamp": time.time(),
            })

        # 收集后台任务完成通知
        bg_notifications = []
        if background_runner:
            bg_notifications = background_runner.collect()

        rounds_since_plan = 0 if called_plan else rounds_since_plan + 1

        # 更新 context（工具表可能变化）
        context["tool_count"] = len(registry.get_definitions())
        context["memory_index"] = read_memory_index(memory_dir) if memory_dir else ""

        if tool_results or bg_notifications:
            user_content = list(tool_results)
            for notif in bg_notifications:
                user_content.append({"type": "text", "text": notif})
            messages.append({"role": "user", "content": user_content})
