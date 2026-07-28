"""MCP 系统 —— 服务连接 + 工具发现 + 动态工具池。

支持 HTTP 类 MCP 服务（如高德 API）和 mock 服务。
connect_mcp("gaode") → 注册 6 个工具 → assemble_tool_pool() 合并到 LLM 可用工具列表。
"""

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from config.config import load_config

# 全局 MCP 客户端注册表
mcp_clients: dict[str, "MCPClient"] = {}

_DISALLOWED_CHARS = re.compile(r"[^a-zA-Z0-9_-]")


def normalize_mcp_name(name: str) -> str:
    return _DISALLOWED_CHARS.sub("_", name)


class MCPClient:
    """MCP 服务客户端：持有工具定义 + 处理器。"""

    def __init__(self, name: str):
        self.name = name
        self.tools: list[dict] = []
        self._handlers: dict[str, callable] = {}

    def register(self, tool_defs: list[dict], handlers: dict[str, callable]):
        self.tools = tool_defs
        self._handlers = handlers

    def call_tool(self, tool_name: str, args: dict) -> str:
        handler = self._handlers.get(tool_name)
        if not handler:
            return f"MCP error: unknown tool '{tool_name}'"
        try:
            return handler(**args)
        except Exception as e:
            return f"MCP error: {e}"


# ═══════════════════════════════════════════════════════════
#  HTTP 工具函数
# ═══════════════════════════════════════════════════════════

def _http_get(url: str) -> str:
    """简单的 HTTP GET，返回 JSON 字符串。"""
    req = urllib.request.Request(url, headers={"User-Agent": "mini-cc/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
        return raw
    except urllib.error.HTTPError as e:
        return json.dumps({"status": "error", "info": f"HTTP {e.code}", "infocode": str(e.code)})
    except Exception as e:
        return json.dumps({"status": "error", "info": str(e), "infocode": "9999"})


# ═══════════════════════════════════════════════════════════
#  高德 MCP 服务注册
# ═══════════════════════════════════════════════════════════

def _gaode_key() -> str:
    cfg = load_config()
    servers = cfg.mcp_servers if hasattr(cfg, "mcp_servers") else {}
    gaode = servers.get("gaode", {})
    return gaode.get("key", "")


def _gaode_url(path: str, params: dict) -> str:
    cfg = load_config()
    servers = cfg.mcp_servers if hasattr(cfg, "mcp_servers") else {}
    base = servers.get("gaode", {}).get("base_url", "https://restapi.amap.com/v3")
    key = _gaode_key()
    if not key:
        key = servers.get("gaode", {}).get("key", "")
    params["key"] = key
    qs = urllib.parse.urlencode(params)
    return f"{base}{path}?{qs}"


def _create_gaode_client() -> MCPClient:
    client = MCPClient("gaode")
    client.register(
        tool_defs=[
            {"name": "geocode", "description": "Convert address to lon/lat coordinates. (readOnly)",
             "inputSchema": {"type": "object",
                             "properties": {"address": {"type": "string",
                                                        "description": "Address or place name in Chinese."}},
                             "required": ["address"]}},
            {"name": "regeocode", "description": "Convert lon/lat to address. (readOnly)",
             "inputSchema": {"type": "object",
                             "properties": {"location": {"type": "string",
                                                         "description": "lon,lat e.g. '116.48,39.98'"}},
                             "required": ["location"]}},
            {"name": "search_poi", "description": "Search POI by keywords. (readOnly)",
             "inputSchema": {"type": "object",
                             "properties": {
                                 "keywords": {"type": "string"},
                                 "city": {"type": "string", "description": "City name or city code."},
                             },
                             "required": ["keywords"]}},
            {"name": "weather", "description": "Get weather info for a city. (readOnly)",
             "inputSchema": {"type": "object",
                             "properties": {"city": {"type": "string", "description": "City code (adcode)."}},
                             "required": ["city"]}},
            {"name": "ip_location", "description": "Get location by IP. (readOnly)",
             "inputSchema": {"type": "object",
                             "properties": {"ip": {"type": "string", "description": "IP address (optional)."}},
                             "required": []}},
            {"name": "district", "description": "Get district/subdistrict list. (readOnly)",
             "inputSchema": {"type": "object",
                             "properties": {
                                 "keywords": {"type": "string", "description": "District name or adcode."},
                                 "subdistrict": {"type": "integer", "description": "Subdistrict level (0-3)."},
                             },
                             "required": ["keywords"]}},
        ],
        handlers={
            "geocode": lambda address, **kw: _http_get(_gaode_url(
                "/geocode/geo", {"address": address})),
            "regeocode": lambda location, **kw: _http_get(_gaode_url(
                "/geocode/regeo", {"location": location})),
            "search_poi": lambda keywords, city="", **kw: _http_get(_gaode_url(
                "/place/text", {"keywords": keywords, "city": city})),
            "weather": lambda city, **kw: _http_get(_gaode_url(
                "/weather/weatherInfo", {"city": city, "extensions": "base"})),
            "ip_location": lambda ip="", **kw: _http_get(_gaode_url(
                "/ip", {"ip": ip} if ip else {})),
            "district": lambda keywords, subdistrict=1, **kw: _http_get(_gaode_url(
                "/config/district", {"keywords": keywords, "subdistrict": str(subdistrict)})),
        })
    return client


# 已知 MCP 服务工厂
_KNOWN_SERVERS = {
    "gaode": _create_gaode_client,
}


def connect_mcp(name: str) -> str:
    if name in mcp_clients:
        return f"MCP server '{name}' already connected"
    factory = _KNOWN_SERVERS.get(name)
    if not factory:
        return f"Unknown server '{name}'. Available: {', '.join(_KNOWN_SERVERS.keys())}"
    mcp_client = factory()
    mcp_clients[name] = mcp_client
    tool_names = [t["name"] for t in mcp_client.tools]
    print(f"  \033[31m[mcp] connected: {name} -> {tool_names}\033[0m")
    return (f"Connected to MCP server '{name}'. "
            f"Discovered {len(mcp_client.tools)} tools: {', '.join(tool_names)}")


def assemble_tool_pool(builtin_tools: list, builtin_handlers: dict) -> tuple[list, dict]:
    """合并 builtin + 所有 MCP 工具。MCP 工具名格式: mcp__{server}__{tool}。"""
    tools = list(builtin_tools)
    handlers = dict(builtin_handlers)
    for server_name, mcp_client in mcp_clients.items():
        safe_server = normalize_mcp_name(server_name)
        for tool_def in mcp_client.tools:
            safe_tool = normalize_mcp_name(tool_def["name"])
            prefixed = f"mcp__{safe_server}__{safe_tool}"
            tools.append({
                "name": prefixed,
                "description": tool_def.get("description", ""),
                "input_schema": tool_def.get("inputSchema", {}),
            })
            tn = tool_def["name"]
            handlers[prefixed] = (lambda *, c=mcp_client, t=tn, **kw: c.call_tool(t, kw))
    return tools, handlers
