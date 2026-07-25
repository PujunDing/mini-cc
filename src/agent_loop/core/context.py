"""上下文组装 —— 从 config.json 读取 system prompt 模板并注入运行时变量。

不再硬编码 prompt 字符串，改为从 Config.system_prompt 获取模板，
格式化时注入 workspace 等运行时上下文。
"""


def build_system_prompt(template: str, workspace: str) -> str:
    """用运行时变量填充 system prompt 模板。

    Args:
        template: prompt 模板（来自 config.json），支持 {workspace} 等占位符。
        workspace: 工作区目录路径。
    """
    return template.format(workspace=workspace)
