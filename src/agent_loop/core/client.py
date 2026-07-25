"""LLM 客户端工厂。

封装 Anthropic 客户端创建逻辑，后续可扩展 OpenAI 等 provider。
"""

from anthropic import Anthropic


def create_client(
    base_url: str | None = None,
    api_key: str | None = None,
) -> Anthropic:
    """创建 Anthropic 客户端实例。

    Args:
        base_url: 自定义 API 端点（如 DeepSeek 的 Anthropic 兼容地址）。
        api_key: API Key，显式传入以避免依赖环境变量。
    """
    kwargs = {}
    if base_url:
        kwargs["base_url"] = base_url
    if api_key:
        kwargs["api_key"] = api_key
    return Anthropic(**kwargs)
