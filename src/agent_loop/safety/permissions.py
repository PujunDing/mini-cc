"""权限 hook —— PreToolUse 事件回调，拦截对受保护目录的写入操作。

被拦截的目录列表由 config.json 的 blocked_write_paths 字段配置。

Hook 签名：permission_hook(tool_name, tool_input) -> str | None
  返回 None  = 放行
  返回 str   = 拦截，字符串作为 tool_result content 告知模型
"""

from config.config import load_config

# 会写入文件的工具名称
_WRITE_TOOLS = {"write_file", "edit_file"}


def _get_blocked_paths() -> list[str]:
    """从配置中读取受保护的目录列表。"""
    return load_config().blocked_write_paths


def permission_hook(tool_name: str, tool_input: dict) -> str | None:
    """PreToolUse hook：拦截对受保护目录的写入。

    Args:
        tool_name: 工具名称。
        tool_input: 工具参数字典。

    Returns:
        None 放行；str 拦截原因。
    """
    if tool_name not in _WRITE_TOOLS:
        return None

    path = tool_input.get("path", "").strip().lower().replace("/", "\\")
    if not path:
        return None

    for blocked in _get_blocked_paths():
        if path.startswith(blocked.lower().replace("/", "\\")):
            print(f"\n\033[31mBLOCKED: {tool_name} → {tool_input.get('path')} "
                  f"(matches '{blocked}')\033[0m")
            return f"Permission denied: writing to {blocked} is not allowed."
    return None
