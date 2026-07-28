"""输出工具 —— 提取 agent_loop 最后 assistant 文本 + print 捕获上下文管理器。

解决 terminal.py 和 web/server.py 中重复的代码块。
"""

import builtins
from contextlib import contextmanager


def extract_last_assistant_text(history: list[dict]) -> str:
    """从消息历史中提取最后一条 assistant 文本回复。"""
    for msg in reversed(history):
        if msg.get("role") != "assistant":
            continue
        content = msg.get("content", "")
        if isinstance(content, list):
            parts = []
            for block in content:
                t = getattr(block, "type", None)
                if t is None and isinstance(block, dict):
                    t = block.get("type")
                if t == "text":
                    txt = getattr(block, "text", "") or (
                        block.get("text", "") if isinstance(block, dict) else "")
                    if txt.strip():
                        parts.append(txt)
            return "\n".join(parts)
        elif isinstance(content, str):
            return content.strip()
    return ""


@contextmanager
def capture_print(emit_fn):
    """上下文管理器：临时将 builtins.print 重定向到 emit_fn(text, end)。

    用法:
        with capture_print(lambda t, e: sse_queue.put(t)):
            agent_loop(...)
    """
    _orig = builtins.print
    builtins.print = lambda *a, **kw: emit_fn(
        " ".join(str(x) for x in a), kw.get("end", "\n"))
    try:
        yield
    finally:
        builtins.print = _orig
