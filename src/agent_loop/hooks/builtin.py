"""内置 hook 实现 —— context_inject / log / large_output / summary。"""


# ── UserPromptSubmit ──────────────────────────────────────

def context_inject_hook(query: str) -> None:
    """用户提交查询时，打印当前工作上下文。"""
    from config.config import load_config
    cfg = load_config()
    print(f"\033[90m[HOOK] workspace: {cfg.cwd}\033[0m")
    return None


# ── PreToolUse ────────────────────────────────────────────

def log_hook(tool_name: str, tool_input: dict) -> None:
    """每次工具调用前打印日志。"""
    args_preview = str(list(tool_input.values()))[:80]
    print(f"\033[90m[HOOK] {tool_name}({args_preview})\033[0m")
    return None


# ── PostToolUse ───────────────────────────────────────────

def large_output_hook(tool_name: str, tool_input: dict, output: str) -> None:
    """工具输出超过 100k 字符时告警。"""
    if len(output) > 100000:
        print(f"\033[33m[HOOK] Large output from {tool_name}: "
              f"{len(output)} chars\033[0m")
    return None


# ── Stop ──────────────────────────────────────────────────

def summary_hook(messages: list[dict]) -> None:
    """loop 退出时打印本轮工具调用统计。"""
    count = 0
    for msg in messages:
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if isinstance(block, dict) and block.get("type") == "tool_result":
                count += 1
    if count > 0:
        print(f"\033[90m[HOOK] session used {count} tool call(s)\033[0m")
    return None
