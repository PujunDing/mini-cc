"""Hook 系统基础设施 —— 事件注册与触发。

4 个生命周期事件：
  UserPromptSubmit  — 用户输入后、发 LLM 前
  PreToolUse        — 工具执行前（可拦截）
  PostToolUse       — 工具执行后
  Stop              — loop 将要退出时

规则：
  - register_hook(event, callback) 按注册顺序排队
  - trigger_hooks(event, *args) 依次调用，第一个返回非 None 的即视为拦截
  - 返回 None 表示不拦截，继续后续 hook
"""

from collections import defaultdict
from typing import Any, Callable

# 回调签名：(...) -> str | None
HookCallback = Callable[..., str | None]

HOOKS: dict[str, list[HookCallback]] = defaultdict(list)


def register_hook(event: str, callback: HookCallback) -> None:
    """注册一个 hook 回调到指定事件。

    Args:
        event: 事件名（UserPromptSubmit / PreToolUse / PostToolUse / Stop）。
        callback: 回调函数，返回 None 继续，返回 str 拦截。
    """
    HOOKS[event].append(callback)


def trigger_hooks(event: str, *args: Any) -> str | None:
    """依次触发指定事件的所有 hook。

    任一 hook 返回非 None 字符串时立即返回该值（短路），
    后续 hook 不再执行。全部返回 None 则返回 None。

    Args:
        event: 事件名。
        *args: 传递给每个回调的参数。

    Returns:
        第一个非 None 的拦截原因字符串，或无拦截返回 None。
    """
    for callback in HOOKS[event]:
        result = callback(*args)
        if result is not None:
            return result
    return None
