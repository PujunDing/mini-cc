"""MCP 测试 —— connect / assemble / tool call / normalize。

用法:
    cd mini-cc/src
    python tests/test_mcp.py
"""

import os
import sys

_src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core.mcp import (
    MCPClient,
    mcp_clients,
    connect_mcp,
    assemble_tool_pool,
    normalize_mcp_name,
    _KNOWN_SERVERS,
)


# ═══════════════════════════════════════════════════════════
#  normalize_mcp_name
# ═══════════════════════════════════════════════════════════

def test_normalize():
    assert normalize_mcp_name("my-server") == "my-server"
    assert normalize_mcp_name("a.b.c") == "a_b_c"
    assert normalize_mcp_name("tool name") == "tool_name"


# ═══════════════════════════════════════════════════════════
#  MCPClient
# ═══════════════════════════════════════════════════════════

def test_mcp_client_register_and_call():
    c = MCPClient("test")
    c.register(
        [{"name": "echo", "description": "Echo. (readOnly)",
          "inputSchema": {"type": "object", "properties": {"msg": {"type": "string"}},
                          "required": ["msg"]}}],
        {"echo": lambda msg: f"Echo: {msg}"}
    )
    assert len(c.tools) == 1
    result = c.call_tool("echo", {"msg": "hello"})
    assert "Echo: hello" == result


def test_mcp_client_unknown_tool():
    c = MCPClient("test")
    c.register([], {})
    result = c.call_tool("nonexistent", {})
    assert "unknown tool" in result.lower()


# ═══════════════════════════════════════════════════════════
#  connect_mcp
# ═══════════════════════════════════════════════════════════

def test_connect_gaode():
    mcp_clients.clear()
    result = connect_mcp("gaode")
    assert "Connected" in result
    assert "6 tools" in result
    assert "gaode" in mcp_clients
    # 验证工具已注册
    client = mcp_clients["gaode"]
    tool_names = [t["name"] for t in client.tools]
    assert "geocode" in tool_names
    assert "weather" in tool_names


def test_connect_already_connected():
    result = connect_mcp("gaode")
    assert "already connected" in result


def test_connect_unknown():
    result = connect_mcp("nonexistent-server")
    assert "Unknown" in result


# ═══════════════════════════════════════════════════════════
#  assemble_tool_pool
# ═══════════════════════════════════════════════════════════

def test_assemble_merges_mcp_tools():
    mcp_clients.clear()
    connect_mcp("gaode")
    builtin_tools = [{"name": "bash", "description": "...",
                       "input_schema": {"type": "object", "properties": {},
                                        "required": []}}]
    builtin_handlers = {"bash": lambda **kw: "bash output"}
    tools, handlers = assemble_tool_pool(builtin_tools, builtin_handlers)
    # 比 builtin 多出 MCP 工具
    assert len(tools) > len(builtin_tools)
    # MCP 工具名有前缀
    mcp_names = [t["name"] for t in tools if t["name"].startswith("mcp__")]
    assert len(mcp_names) == 6  # gaode 有 6 个工具
    assert "mcp__gaode__geocode" in mcp_names
    # MCP handler 可用
    assert "mcp__gaode__geocode" in handlers


def test_assemble_empty_mcp():
    mcp_clients.clear()
    builtin_tools = [{"name": "bash", "description": "...",
                       "input_schema": {"type": "object", "properties": {},
                                        "required": []}}]
    builtin_handlers = {"bash": lambda **kw: "ok"}
    tools, handlers = assemble_tool_pool(builtin_tools, builtin_handlers)
    assert len(tools) == 1


# ═══════════════════════════════════════════════════════════
#  Gaode API call (no real API key — tests error path)
# ═══════════════════════════════════════════════════════════

def test_gaode_tool_call_no_key():
    """无 API key 时返回错误 JSON 而非崩溃。"""
    mcp_clients.clear()
    connect_mcp("gaode")
    client = mcp_clients["gaode"]
    result = client.call_tool("geocode", {"address": "Beijing"})
    assert "status" in result.lower()


# ═══════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("normalize name",            test_normalize),
        ("mcp client register call",  test_mcp_client_register_and_call),
        ("mcp client unknown tool",   test_mcp_client_unknown_tool),
        ("connect gaode",             test_connect_gaode),
        ("connect already connected", test_connect_already_connected),
        ("connect unknown",           test_connect_unknown),
        ("assemble merges mcp",       test_assemble_merges_mcp_tools),
        ("assemble empty mcp",        test_assemble_empty_mcp),
        ("gaode call no key",         test_gaode_tool_call_no_key),
    ]

    passed = 0
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"  PASS  {name}")
            passed += 1
        except AssertionError as e:
            print(f"  FAIL  {name}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ERROR {name}: {type(e).__name__}: {e}")
            failed += 1

    print(f"\n{passed} passed, {failed} failed, {len(tests)} total")
    if failed > 0:
        sys.exit(1)
