# CLAUDE.md

This file provides guidance to Claude Code when working with this repository.

## Project overview

mini-cc is a minimal Python reimplementation of the Claude Code AI coding agent,
built for learning purposes. It follows Claude Code's 5-layer architecture:
Surface → Core → Safety → Hook → Session.

## Environment

```
conda activate py310
```

All commands below assume the conda `py310` environment is active and the working
directory is `src/`.

## Running

```bash
cd src
python main.py
```

## Testing

```bash
cd src
python tests/test_stream.py          # streaming SSE (3 tests)
python tests/test_tools.py           # tool system (29 tests)
python tests/test_permissions.py     # permission hook (13 tests)
python tests/test_hooks.py           # hook system (12 tests)
```

All 54 tests pass.

## Architecture

```
mini-cc/
├── workspace/               # Agent workspace (default cwd)
├── CLAUDE.md
├── README.md
├── project.toml
├── .env.example
│
└── src/
    ├── main.py              # CLI entry: REPL + wiring + hook registration
    │
    ├── config/
    │   ├── config.py         # Config dataclass: env vars + config.json
    │   └── config.json       # system_prompt, max_tokens, blocked_write_paths
    │
    ├── agent_loop/
    │   ├── core/
    │   │   ├── loop.py       # Agent loop: stream SSE → trigger hooks → execute tools
    │   │   ├── client.py     # Anthropic client factory
    │   │   └── context.py    # System prompt: template.format(workspace=...)
    │   │
    │   ├── tools/
    │   │   ├── __init__.py   # safe_path() utility
    │   │   ├── base.py       # Tool ABC + ToolRegistry
    │   │   ├── bash.py       # BashTool
    │   │   ├── read.py       # ReadTool
    │   │   ├── write.py      # WriteTool
    │   │   ├── edit.py       # EditTool
    │   │   ├── glob.py       # GlobTool
    │   │   └── grep.py       # (placeholder)
    │   │
    │   ├── safety/
    │   │   ├── permissions.py # permission_hook(tool_name, input) -> str|None
    │   │   └── sandbox.py     # (placeholder)
    │   │
    │   ├── hooks/
    │   │   ├── manager.py     # HOOKS dict + register_hook() + trigger_hooks()
    │   │   └── builtin.py     # context_inject/log/large_output/summary hooks
    │   │
    │   └── session/
    │       ├── transcript.py  # (placeholder)
    │       └── memory.py      # (placeholder)
    │
    ├── ui/
    │   └── console.py         # (placeholder)
    │
    └── tests/
        ├── test_stream.py      # 3 streaming tests
        ├── test_tools.py       # 29 tool tests
        ├── test_permissions.py # 13 permission tests
        ├── test_hooks.py       # 12 hook system tests
        └── test_loop.py        # (placeholder)
```

## Key patterns

### Config system
`config.json` holds user-editable settings (system_prompt, max_tokens,
blocked_write_paths). `config.py` reads both environment variables AND
config.json into a `Config` dataclass. Runtime placeholders ({workspace})
are formatted by `context.py`.

### Tool system
All tools extend `Tool` (in `tools/base.py`) and are registered via
`ToolRegistry`. Each tool defines `name`, `description`, `input_schema`
(JSON Schema), and an `execute(**kwargs) -> str` method. File tools use
`safe_path()` from `tools/__init__.py` for workspace isolation.

To add a tool:
1. Create `tools/foo.py` with a `FooTool(Tool)` class
2. Import and register in `main.py`

### Hook system
4 lifecycle events: `UserPromptSubmit`, `PreToolUse`, `PostToolUse`, `Stop`.
Hooks return `str|None`: `None` = pass through, `str` = intercept (blocked
reason, returned to model as tool_result content). Same event can have
multiple hooks; first non-None return wins (short-circuit).

5 hooks are registered in `main.py`:
| Hook | Event | Behavior |
|------|-------|----------|
| context_inject_hook | UserPromptSubmit | Print workspace path |
| permission_hook | PreToolUse | Block writes to paths in blocked_write_paths |
| log_hook | PreToolUse | Log every tool call |
| large_output_hook | PostToolUse | Warn if output > 100k chars |
| summary_hook | Stop | Print tool call count |

To add a hook: write a function returning `str|None`, then
`register_hook("EventName", your_fn)` in `main.py`.

### Streaming
The agent loop uses `client.messages.stream()` with SSE. Text tokens
print in real-time via `stream.text_stream`. `stream.get_final_message()`
provides the complete message for tool_use extraction.

### Permission / blocked paths
`config.json` → `blocked_write_paths` array defines protected directories.
`permission_hook` (PreToolUse) checks write_file/edit_file paths against
this list (case-insensitive, `/` and `\` normalized). Blocked → returns
"Permission denied: ..." as tool_result content.

### Workspace
Default workspace is `<project-root>/workspace/`. Changed via `config.cwd`.

## Current status

| Layer   | Status |
|---------|--------|
| Surface | CLI done, UI placeholder |
| Core    | Loop (streaming + hooks), client, context done |
| Tools   | bash, read_file, write_file, edit_file, glob done; grep placeholder |
| Safety  | permission_hook done; sandbox placeholder |
| Hooks   | manager + 4 builtin hooks done |
| Session | placeholder |
| Config  | env + config.json done |
| Tests   | 54 tests (stream/tools/permissions/hooks); loop test placeholder |
