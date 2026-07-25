"""子 Agent 系统 —— 独立上下文 + 工具裁剪 + 摘要返回。

父 Agent 通过 task 工具调用 spawn_subagent()，
子 Agent 拥有全新的 messages[] 和裁剪后的工具集，
执行完毕后只返回最终文本摘要，中间消息全部丢弃。
"""

from pathlib import Path

from anthropic import Anthropic

from agent_loop.hooks.manager import trigger_hooks
from agent_loop.tools.base import ToolRegistry
from agent_loop.tools.bash import BashTool
from agent_loop.tools.read import ReadTool
from agent_loop.tools.write import WriteTool
from agent_loop.tools.edit import EditTool
from agent_loop.tools.glob import GlobTool


def _extract_text(content) -> str:
    """从 Anthropic content blocks 中提取纯文本。"""
    if not isinstance(content, list):
        return str(content)
    parts = []
    for block in content:
        t = getattr(block, "type", None)
        if t == "text":
            parts.append(getattr(block, "text", ""))
    return "\n".join(parts)


def _build_sub_registry(workspace: Path) -> ToolRegistry:
    """构建子 Agent 的工具注册表（bash/read/write/edit/glob，无 task/plan）。"""
    r = ToolRegistry()
    r.register(BashTool(workspace=workspace))
    r.register(ReadTool(workspace=workspace))
    r.register(WriteTool(workspace=workspace))
    r.register(EditTool(workspace=workspace))
    r.register(GlobTool(workspace=workspace))
    return r


def spawn_subagent(
    description: str,
    client: Anthropic,
    model: str,
    system: str,
    workspace: Path,
    max_turns: int = 30,
    max_tokens: int = 8000,
) -> str:
    """启动子 Agent 执行指定任务，返回最终文本摘要。

    Args:
        description: 任务描述（作为子 Agent 的第一条 user 消息）。
        client: Anthropic 客户端（复用父 Agent 的连接）。
        model: 模型 ID。
        system: 子 Agent 的 system prompt。
        workspace: 工作区路径。
        max_turns: 最大工具调用轮数（安全上限）。
        max_tokens: 每次 LLM 调用的最大输出 token 数。

    Returns:
        子 Agent 最后一轮的文本摘要。
    """
    registry = _build_sub_registry(workspace)
    tool_definitions = registry.get_definitions()

    # 全新上下文，只有任务描述
    messages = [{"role": "user", "content": description}]

    print(f"\n\033[35m[Subagent spawned]\033[0m")

    for _ in range(max_turns):
        with client.messages.stream(
            model=model,
            system=system,
            messages=messages,
            tools=tool_definitions,
            max_tokens=max_tokens,
        ) as stream:
            for text in stream.text_stream:
                pass  # 子 Agent 不打印文本流，只打印工具调用
            response = stream.get_final_message()

        messages.append({"role": "assistant", "content": response.content})

        # 子 Agent 结束 → 提取摘要
        if response.stop_reason != "tool_use":
            break

        # 执行工具
        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue

            tool_name = block.name
            tool_input = block.input

            # PreToolUse hooks（权限拦截同样生效）
            blocked = trigger_hooks("PreToolUse", tool_name, tool_input)
            if blocked:
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(blocked),
                })
                continue

            output = registry.execute(tool_name, **tool_input)

            trigger_hooks("PostToolUse", tool_name, tool_input, output)

            # 终端回显（截断）
            preview = output[:100].replace("\n", " ").strip()
            print(f"  \033[90m[sub] {tool_name}: {preview}\033[0m")

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": output,
            })

        if tool_results:
            messages.append({"role": "user", "content": tool_results})

    # 提取最终文本摘要
    for msg in reversed(messages):
        if msg["role"] == "assistant":
            text = _extract_text(msg["content"])
            if text.strip():
                print(f"\033[35m[Subagent done]\033[0m")
                return text

    # fallback
    print(f"\033[35m[Subagent done — no text output]\033[0m")
    return "Subagent completed but produced no text summary."
