"""Agent 主循环 —— 整个 mini-cc 的核心。

模式:
    with client.messages.stream(...) as stream:
        for text in stream.text_stream:      # 实时逐 token 打印
            print(text, ...)
        final_msg = stream.get_final_message()
        if final_msg.stop_reason == "tool_use":
            PreToolUse hooks → execute → PostToolUse hooks → loop
        else:
            Stop hooks → return

所有扩展逻辑（权限、日志、告警、统计）均通过 hook 系统注入，
loop 本身只负责流式调用 LLM + 工具执行 + 在 3 个时机触发 hooks。
"""

from anthropic import Anthropic

from agent_loop.hooks.manager import trigger_hooks
from agent_loop.tools.base import ToolRegistry


def _print_usage(response) -> None:
    """打印本轮 token 用量（输入/输出）。"""
    try:
        u = response.usage
        print(f"\033[90m[token] in: {u.input_tokens:,} | out: {u.output_tokens:,}\033[0m")
    except Exception:
        pass  # 某些 endpoint 不返回 usage，静默忽略


def agent_loop(
    client: Anthropic,
    model: str,
    system: str,
    messages: list[dict],
    registry: ToolRegistry,
    max_tokens: int = 8000,
):
    """执行 agent 主循环（流式 SSE）。

    Args:
        client: Anthropic 客户端实例。
        model: 模型 ID。
        system: system prompt 字符串。
        messages: 消息列表（会被原地修改）。
        registry: 工具注册表。
        max_tokens: 每次 LLM 调用的最大输出 token 数。
    """
    tool_definitions = registry.get_definitions()

    rounds_since_plan = 0

    while True:
        # ── nag 提醒：连续 3 轮未更新计划时注入提示 ──
        if rounds_since_plan >= 3 and messages:
            messages.append({
                "role": "user",
                "content": "<reminder>Use plan to update your task list.</reminder>",
            })
            rounds_since_plan = 0

        # ── 流式调用 LLM ──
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

        # ── token 用量回显 ──
        _print_usage(response)

        messages.append({"role": "assistant", "content": response.content})

        # ── 模型结束本轮 → 触发 Stop hooks → 退出 ──
        if response.stop_reason != "tool_use":
            print()
            force = trigger_hooks("Stop", messages)
            if force:
                messages.append({"role": "user", "content": force})
                continue  # hook 注入了新消息，再跑一轮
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

            # PreToolUse hooks：回显 + 权限等拦截逻辑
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

            # plan 工具调用 → 重置 nag 计数器
            if tool_name == "plan":
                called_plan = True

            # PostToolUse hooks：输出后处理（告警等）
            trigger_hooks("PostToolUse", tool_name, tool_input, output)

            

            # 消息历史保留完整内容
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": output,
            })

        # nag 计数器：调用了 plan 则归零，否则 +1
        rounds_since_plan = 0 if called_plan else rounds_since_plan + 1

        if tool_results:
            messages.append({"role": "user", "content": tool_results})
