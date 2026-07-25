"""工具层 —— 自描述 Tool 基类 + Registry + 共享工具函数。"""

from pathlib import Path


def safe_path(path: str, workspace: Path) -> Path:
    """将相对路径解析为工作区内的绝对路径，防止路径穿越攻击。

    Args:
        path: 用户提供的相对路径。
        workspace: 工作区根目录。

    Returns:
        工作区内的绝对路径。

    Raises:
        ValueError: 路径越界（试图访问工作区外的文件）。
    """
    resolved = (workspace / path).resolve()
    if not resolved.is_relative_to(workspace):
        raise ValueError(f"Path escapes workspace: {path}")
    return resolved
