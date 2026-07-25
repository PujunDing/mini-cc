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
python tests/test_stream.py          # streaming SSE (3)
python tests/test_tools.py           # tool system (29)
python tests/test_permissions.py     # permission hook (13)
python tests/test_hooks.py           # hook system (12)
python tests/test_plan.py            # plan tool (15)
python tests/test_subagent.py        # subagent (10)
python tests/test_skills.py          # skill system (11)
```

All 90 tests pass.

## Architecture

```
mini-cc/
├── workspace/               # Agent workspace (default cwd)
├── skills/                  # Project-level skills (SKILL.md per subdirectory)
├── CLAUDE.md / README.md
├── project.toml
├── .env.example
│
└── src/
    ├── main.py              # CLI entry: REPL + wiring + hook/skill registration
    │
    ├── config/
    │   ├── config.py         # Config dataclass: env vars + config.json
    │   └── config.json       # system_prompt (array), max_tokens, blocked_write_paths
    │
    ├── agent_loop/
    │   ├── core/
    │   │   ├── loop.py       # Agent loop: stream SSE → trigger hooks → exec tools
    │   │   ├── client.py     # Anthropic client factory
    │   │   ├── context.py    # System prompt: template + skill catalog
    │   │   ├── subagent.py   # Subagent engine: spawn_subagent() with fresh context
    │   │   └── skills.py     # Skill system: scan/parse YAML frontmatter, catalog, load
    │   │
    │   ├── tools/            # 8 tools (bash/read/write/edit/glob/plan/task/load_skill)
    │   │   ├── __init__.py   # safe_path() utility
    │   │   ├── base.py       # Tool ABC + ToolRegistry (execute param: tool_name)
    │   │   ├── bash.py       # BashTool (encoding=utf-8, errors=replace)
    │   │   ├── read.py       # ReadTool
    │   │   ├── write.py      # WriteTool
    │   │   ├── edit.py       # EditTool
    │   │   ├── glob.py       # GlobTool
    │   │   ├── plan.py       # PlanTool → workspace/.plan/{name}.md
    │   │   ├── task.py       # TaskTool → spawn_subagent()
    │   │   ├── skill.py      # LoadSkillTool → load_skill()
    │   │   └── grep.py       # (placeholder)
    │   │
    │   ├── safety/
    │   │   ├── permissions.py # permission_hook(tool_name, input) -> str|None
    │   │   └── sandbox.py     # (placeholder)
    │   │
    │   ├── hooks/
    │   │   ├── manager.py     # HOOKS dict + register_hook() + trigger_hooks()
    │   │   └── builtin.py     # 5 hooks: context_inject/log/display_output/large_output/summary
    │   │
    │   └── session/
    │       ├── transcript.py  # (placeholder)
    │       └── memory.py      # (placeholder)
    │
    ├── ui/
    │   └── console.py         # (placeholder)
    │
    └── tests/                 # 7 test files, 90 tests, all pass
        ├── test_stream.py
        ├── test_tools.py
        ├── test_permissions.py
        ├── test_hooks.py
        ├── test_plan.py
        ├── test_subagent.py
        └── test_skills.py
```

## Key patterns

### Config system
`config.json` holds user-editable settings. `system_prompt` and `sub_system_prompt`
are **arrays of strings** joined with `\n` — easy to add/remove lines without touching
Python code. Runtime placeholders `{workspace}` are formatted by `context.py`.

### Tool system
All tools extend `Tool` (in `tools/base.py`). Each defines `name`, `description`,
`input_schema` (JSON Schema), and `execute(**kwargs) -> str`. File tools use
`safe_path()` for workspace isolation. `ToolRegistry.execute(tool_name, **params)`
uses `tool_name` (not `name`) to avoid conflict with tools that have a `name` param.

To add a tool: create `tools/foo.py` → register in `main.py`.

### Hook system
4 lifecycle events: `UserPromptSubmit`, `PreToolUse`, `PostToolUse`, `Stop`.
6 hooks registered in `main.py`:

| Hook | Event | Behavior |
|------|-------|----------|
| context_inject_hook | UserPromptSubmit | Print workspace path |
| permission_hook | PreToolUse | Block writes to blocked_write_paths |
| log_hook | PreToolUse | Terminal echo: formatted tool call display |
| display_output_hook | PostToolUse | Terminal echo: truncated tool output |
| large_output_hook | PostToolUse | Warn if output > 100k chars |
| summary_hook | Stop | Print tool call count |

Hooks return `str|None`: `None` = pass, `str` = intercept. First non-None wins.

### Plan system
`PlanTool` writes task lists to `workspace/.plan/{name}.md` as Markdown with
`- [ ]` / `- [▸]` / `- [✓]` checkboxes. When called without `todos`, returns the
existing plan file content. A nag reminder fires after 3 tool_use rounds without
a `plan` call.

### Subagent system
`TaskTool` calls `spawn_subagent()` which creates a fresh `messages=[]` with only
the task description. Subagent has bash/read/write/edit/glob but NO plan and NO
task (no recursion). Max 30 turns. Returns only the final text summary — all
intermediate messages are discarded. Hook system (permissions, display) still
applies to subagent tool calls.

### Skill system
Two-layer on-demand loading:
1. **Layer 1 (startup):** `scan_skills()` parses YAML frontmatter of every
   `skills/{name}/SKILL.md`, builds a catalog of `name: description`, injected
   into the system prompt (~100 tokens).
2. **Layer 2 (on-demand):** Model calls `load_skill("name")` → full SKILL.md
   content returned via tool_result (~2000 tokens), used then discarded.

Skills are project-level only: `mini-cc/skills/`.

### Streaming & token usage
The agent loop uses `client.messages.stream()` with SSE. Text prints in real-time.
After each response, `[token] in: N | out: N` shows context/token usage.

### Permission / blocked paths
`config.json` → `blocked_write_paths` array. `permission_hook` checks
write_file/edit_file paths (case-insensitive,`/` `\` normalized).

### Workspace
Default: `<project-root>/workspace/`. Configurable via `config.cwd`.

## Current status

| Layer   | Status |
|---------|--------|
| Surface | CLI done, UI placeholder |
| Core    | Loop (streaming + hooks + nag), client, context, subagent, skills done |
| Tools   | 8 tools: bash/read/write/edit/glob/plan/task/load_skill; grep placeholder |
| Safety  | permission_hook done; sandbox placeholder |
| Hooks   | manager + 5 builtin hooks done |
| Session | placeholder |
| Config  | env + config.json (array prompts) done |
| Skills  | scan/parse/catalog/load done; 1 skill installed (learning-opportunities) |
| Tests   | 90 tests across 7 files, all pass |
