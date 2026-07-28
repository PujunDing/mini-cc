"""配置加载 —— 从环境变量 + config.json 读取所有配置项。"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# 自动加载 .env 文件
load_dotenv(override=True)

# config.json 与本文件同目录
_CONFIG_JSON = Path(__file__).parent / "config.json"


def _load_json() -> dict:
    """读取 config.json，文件不存在则返回空字典。"""
    if _CONFIG_JSON.exists():
        with open(_CONFIG_JSON, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _prompt(value: str | list[str]) -> str:
    """将字符串或字符串数组统一为 prompt 文本。

    数组时用 \\n 拼接，方便 config.json 中逐条编辑。
    """
    if isinstance(value, list):
        return "\n".join(value)
    return value


@dataclass
class Config:
    """mini-cc 运行配置。

    环境变量优先级高于 config.json：
      - model / base_url / api_key 来自环境变量
      - system_prompt 来自 config.json（方便随时修改）
      - cwd 默认为项目根目录下的 workspace/
    """

    model: str = field(
        default_factory=lambda: os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
    )
    base_url: str | None = field(
        default_factory=lambda: os.getenv("ANTHROPIC_BASE_URL")
    )
    api_key: str | None = field(
        default_factory=lambda: os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN")
    )
    # ── 以下从 config.json 读取 ──
    max_tokens: int = field(
        default_factory=lambda: _load_json().get("max_tokens", 8000)
    )
    system_prompt: str = field(
        default_factory=lambda: _prompt(_load_json().get(
            "system_prompt",
            "You are a coding agent at {cwd}. Use tools to solve tasks. Act, don't explain.",
        ))
    )
    blocked_write_paths: list[str] = field(
        default_factory=lambda: _load_json().get("blocked_write_paths", [])
    )
    sub_system_prompt: str = field(
        default_factory=lambda: _prompt(_load_json().get(
            "sub_system_prompt",
            "You are a subagent at {workspace}. Complete the assigned task, "
            "then return a concise summary.",
        ))
    )
    compaction: dict = field(
        default_factory=lambda: _load_json().get("compaction", {})
    )
    memory: dict = field(
        default_factory=lambda: _load_json().get("memory", {})
    )
    recovery: dict = field(
        default_factory=lambda: _load_json().get("recovery", {})
    )
    background: dict = field(
        default_factory=lambda: _load_json().get("background", {})
    )
    cron: dict = field(
        default_factory=lambda: _load_json().get("cron", {})
    )
    mcp_servers: dict = field(
        default_factory=lambda: _load_json().get("mcp_servers", {})
    )

    # ── 工作区路径（默认：项目根目录/workspace） ──
    # _CONFIG_JSON 位于 src/config/ → parents[2] 为项目根目录
    cwd: Path = field(
        default_factory=lambda: _CONFIG_JSON.parents[2] / "workspace"
    )

    def __post_init__(self):
        if self.base_url:
            os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)


# 全局单例
_config: Config | None = None


def load_config() -> Config:
    global _config
    if _config is None:
        _config = Config()
    return _config
