"""Agent 主循环 —— 整个 mini-cc 的核心。

模式:
    L3→L1→L2→[L4 check] 压缩管线
        ↓
    LLM (流式 SSE)
        ↓
    PreToolUse hooks → execute → PostToolUse hooks → loop

所有扩展逻辑（压缩、权限、日志、告警、统计）均通过独立模块注入，
loop 本身只负责编排调用顺序。
"""

from pathlib import Path

from anthropic import Anthropic

from agent_loop.core.compact import (
    estimate_size,
    snip_compact,
    micro_compact,
    tool_result_budget,
    compact_history,
    reactive_compact,
)
from agent_loop.hooks.manager import trigger_hooks
from agent_loop.tools.base import ToolRegistry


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
    system: str,
    messages: list[dict],
    registry: ToolRegistry,
    max_tokens: int = 8000,
    transcript_dir: Path | None = None,
    results_dir: Path | None = None,
    context_limit: int = 50000,
    keep_recent: int = 3,
    persist_threshold: int = 30000,
    max_messages: int = 50,
    max_reactive_retries: int = 1,
):
    """执行 agent 主循环（流式 SSE + 上下文压缩）。

    Args:
        client: Anthropic 客户端实例。
        model: 模型 ID。
        system: system prompt 字符串。
        messages: 消息列表（会被原地修改）。
        registry: 工具注册表。
        max_tokens: 每次 LLM 调用的最大输出 token 数。
        transcript_dir: 对话存档目录。
        results_dir: 大工具结果落盘目录。
        context_limit: L4 压缩阈值（字符数）。
        keep_recent: L2 保留的最近 tool_result 数。
        persist_threshold: L3 落盘阈值（字符数）。
        max_messages: L1 裁剪阈值（消息条数）。
        max_reactive_retries: emergency 最大重试次数。
    """
    tool_definitions = registry.get_definitions()

    rounds_since_plan = 0
    reactive_retries = 0

    while True:
        # ── nag 提醒 ──
        if rounds_since_plan >= 3 and messages:
            messages.append({
                "role": "user",
                "content": "<reminder>Use plan to update your task list.</reminder>",
            })
            rounds_since_plan = 0

        # ── 上下文压缩管线（便宜优先：L3 → L1 → L2 → [L4]） ──
        if results_dir:
            messages[:] = tool_result_budget(messages, persist_threshold=persist_threshold, results_dir=results_dir)
        messages[:] = snip_compact(messages, max_messages=max_messages)
        messages[:] = micro_compact(messages, keep_recent=keep_recent)

        if estimate_size(messages) > context_limit:
            print("[auto compact]")
            messages[:] = compact_history(messages, client, model, transcript_dir, max_tokens=2000)
            reactive_retries = 0

        # ── 流式调用 LLM ──
        try:
            with client.messages.stream(
                model=model,
                system=system,
                messages=messages,
                tools=tool_definitions,
                max_tokens=max_tokens,
            ) as stream:
                for text in stream.text_stream:
                    print(text, end="", flush=True)
                response = stream.get_final_message()
            reactive_retries = 0  # 成功则重置
        except Exception as e:
            err = str(e).lower()
            if ("prompt_too_long" in err or "too many tokens" in err or "400" in err) and reactive_retries < max_reactive_retries:
                print("[reactive compact]")
                messages[:] = reactive_compact(messages, client, model, transcript_dir, max_tokens=2000)
                reactive_retries += 1
                continue
            raise

        # ── token 用量回显 ──
        _print_usage(response)

        messages.append({"role": "assistant", "content": response.content})

        # ── 模型结束本轮 → Stop hooks → 退出 ──
        if response.stop_reason != "tool_use":
            print()
            force = trigger_hooks("Stop", messages)
            if force:
                messages.append({"role": "user", "content": force})
                continue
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

            # compact 工具：立即执行压缩，结束本轮
            if tool_name == "compact":
                print("\033[35m[compacting...]\033[0m")
                messages[:] = compact_history(messages, client, model, transcript_dir, max_tokens=2000)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": "[Compacted. Conversation history has been summarized.]",
                })
                break

            # PreToolUse hooks：回显 + 权限拦截
            blocked = trigger_hooks("PreToolUse", tool_name, tool_input)
            if blocked:
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(blocked),
                })
                continue

            # 执行工具
            output = registry.execute(tool_name, **tool_input)

            if tool_name == "plan":
                called_plan = True

            # PostToolUse hooks：输出回显 + 告警
            trigger_hooks("PostToolUse", tool_name, tool_input, output)

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": output,
            })

        # nag 计数器
        rounds_since_plan = 0 if called_plan else rounds_since_plan + 1

        if tool_results:
            messages.append({"role": "user", "content": tool_results})
