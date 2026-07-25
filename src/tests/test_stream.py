"""Test streaming SSE output — 验证流式输出在 DeepSeek 端点上正常工作。

用法:
    cd mini-cc/src
    python tests/test_stream.py
"""

import os
import sys

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from config.config import load_config
from agent_loop.core.client import create_client
from agent_loop.tools.base import ToolRegistry
from agent_loop.tools.bash import BashTool


def test_text_only():
    """测试纯文本流式输出。"""
    config = load_config()
    client = create_client(base_url=config.base_url, api_key=config.api_key)

    print("=" * 50)
    print("Test 1: Pure text streaming (no tools)")
    print("=" * 50)

    messages = [{"role": "user", "content": "用中文从1数到5，一行一个数字。"}]

    with client.messages.stream(
        model=config.model,
        system="You are a helpful assistant.",
        messages=messages,
        max_tokens=200,
    ) as stream:
        print("[streaming] ", end="", flush=True)
        text_chunks = 0
        for text in stream.text_stream:
            print(text, end="", flush=True)
            text_chunks += 1
        print()

        final = stream.get_final_message()
        print(f"[chunks received: {text_chunks}]")
        print(f"[stop_reason: {final.stop_reason}]")

        # 验证最终消息包含文本 block
        text_blocks = [b for b in final.content if b.type == "text"]
        print(f"[text blocks: {len(text_blocks)}]")
        assert len(text_blocks) > 0, "FAIL: expected at least one text block"
        assert final.stop_reason == "end_turn", f"FAIL: expected end_turn, got {final.stop_reason}"

    print("PASS\n")


def test_tool_use():
    """测试流式输出 + 工具调用。"""
    config = load_config()
    client = create_client(base_url=config.base_url, api_key=config.api_key)

    registry = ToolRegistry()
    registry.register(BashTool())

    print("=" * 50)
    print("Test 2: Streaming with tool use")
    print("=" * 50)

    messages = [
        {"role": "user", "content": "执行命令 echo hello-streaming 并告诉我结果"}
    ]

    with client.messages.stream(
        model=config.model,
        system="You are a coding agent. Use bash to solve tasks.",
        messages=messages,
        tools=registry.get_definitions(),
        max_tokens=500,
    ) as stream:
        print("[streaming] ", end="", flush=True)
        for text in stream.text_stream:
            print(text, end="", flush=True)
        print()

        final = stream.get_final_message()
        print(f"[stop_reason: {final.stop_reason}]")

        for block in final.content:
            if block.type == "text":
                print(f"[text] {block.text[:120]}")
            elif block.type == "tool_use":
                print(f"[tool] {block.name}: {block.input}")
                # 执行工具
                result = registry.execute(block.name, **block.input)
                print(f"[tool_result] {result.strip()}")

        # 验证 stop_reason
        assert final.stop_reason == "tool_use", (
            f"FAIL: expected tool_use, got {final.stop_reason}"
        )
        tool_blocks = [b for b in final.content if b.type == "tool_use"]
        assert len(tool_blocks) > 0, "FAIL: expected at least one tool_use block"

    print("PASS\n")


def test_no_text_before_tool():
    """测试模型直接调用工具、无前置文本的情况。"""
    config = load_config()
    client = create_client(base_url=config.base_url, api_key=config.api_key)

    registry = ToolRegistry()
    registry.register(BashTool())

    print("=" * 50)
    print("Test 3: Direct tool call (no preceding text)")
    print("=" * 50)

    messages = [{"role": "user", "content": "echo done"}]

    with client.messages.stream(
        model=config.model,
        system="You are a coding agent. Use bash for ALL tasks. "
               "Call the bash tool directly, do not output any text before calling tools.",
        messages=messages,
        tools=registry.get_definitions(),
        max_tokens=200,
    ) as stream:
        print("[streaming] ", end="", flush=True)
        text_count = 0
        for text in stream.text_stream:
            print(text, end="", flush=True)
            text_count += 1
        if text_count == 0:
            print("(no text — direct tool call)")
        else:
            print()

        final = stream.get_final_message()
        print(f"[text chunks: {text_count}]")
        print(f"[stop_reason: {final.stop_reason}]")

        for block in final.content:
            if block.type == "text":
                print(f"[text] {block.text[:120]}")
            elif block.type == "tool_use":
                print(f"[tool] {block.name}: {block.input}")

        # 即使没有文本输出，tool_use 也应该正常工作
        assert final.stop_reason == "tool_use", (
            f"FAIL: expected tool_use, got {final.stop_reason}"
        )

    print("PASS\n")


if __name__ == "__main__":
    test_text_only()
    test_tool_use()
    test_no_text_before_tool()
    print("=" * 50)
    print("ALL TESTS PASSED")
