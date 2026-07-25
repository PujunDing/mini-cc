"""内置 hook 实现 —— context_inject / log / display_output / large_output / summary。"""


def _truncate_values(d: dict, max_len: int = 150) -> dict:
    """复制 dict，其中超过 max_len 的字符串值截断加省略号。"""
    result = {}
    for k, v in d.items():
        if isinstance(v, str) and len(v) > max_len:
            result[k] = v[:max_len] + "..."
        else:
            result[k] = v
    return result


# ── UserPromptSubmit ──────────────────────────────────────

def context_inject_hook(query: str) -> None:
    """用户提交查询时，打印当前工作上下文。"""
    from config.config import load_config
    cfg = load_config()
    print(f"\033[90m[HOOK] workspace: {cfg.cwd}\033[0m")
    return None


# ── PreToolUse ────────────────────────────────────────────

def log_hook(tool_name: str, tool_input: dict) -> None:
    """终端回显：格式化打印工具调用及其参数。"""
    if tool_name == "bash":
        print(f"\033[33m$ {tool_input.get('command', '')}\033[0m")
    else:
        display_input = _truncate_values(tool_input, max_len=150)
        print(f"\033[33m[{tool_name}] {display_input}\033[0m")
    return None


# ── PostToolUse ───────────────────────────────────────────

def display_output_hook(tool_name: str, tool_input: dict, output: str) -> None:
    """终端回显：打印工具输出（超过 150 字符截断）。"""
    if len(output) > 150:
        print(output[:150] + "...")
    else:
        print(output)
    return None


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
