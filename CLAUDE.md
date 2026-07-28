# CLAUDE.md

This file provides guidance to Claude Code when working with this repository.

## Project overview

mini-cc is a minimal Python reimplementation of the Claude Code AI coding agent,
built for learning purposes. Architecture: Surface → Core → Safety → Hook → Session.

## Environment

```
conda activate py310
```

All commands below assume `src/` is the working directory.

## Running

```bash
cd src
python main.py              # Terminal UI (prompt_toolkit)
python -m ui.web.server     # Web UI (Flask SSE) → http://localhost:8765
```

## Testing

```bash
cd src
# All 19 suites (run individually):
python tests/test_tools.py           # tools (29)
python tests/test_compact.py         # compaction (21)
python tests/test_plan.py            # plan tool (15)
python tests/test_cron.py            # cron scheduler (15)
python tests/test_permissions.py     # permissions (13)
python tests/test_hooks.py           # hook system (12)
python tests/test_recovery.py        # error recovery (11)
python tests/test_skills.py          # skill system (11)
python tests/test_context.py         # system prompt (10)
python tests/test_subagent.py        # subagent (10)
python tests/test_mcp.py             # MCP + Gaode (9)
python tests/test_worktree.py        # worktree (9)
python tests/test_background.py      # background tasks (8)
python tests/test_autonomous.py      # autonomous agent (7)
python tests/test_message_bus.py     # message bus (7)
python tests/test_task_system.py     # task system (7)
python tests/test_team_protocol.py   # team protocol (7)
python tests/test_memory.py          # memory (6)
python tests/test_stream.py          # streaming SSE (3)
```

All tests pass.

## Architecture

```
mini-cc/
├── workspace/               # Agent workspace (default cwd)
├── skills/                  # 7 project-level skills
├── CLAUDE.md / README.md / project.toml / .env.example
│
└── src/
    ├── main.py              # Terminal entry (~30 lines: setup + TerminalUI)
    │
    ├── config/
    │   ├── config.py         # Config dataclass (env vars + config.json)
    │   └── config.json       # system_prompt (array), max_tokens, blocked_write_paths,
    │                         # compaction, memory, cron, recovery, mcp_servers, background
    │
    ├── agent_loop/
    │   ├── core/
    │   │   ├── agent_setup.py # setup_agent() → AgentSession dataclass
    │   │   ├── loop.py        # Main loop: stream SSE → compress → hooks → tools
    │   │   ├── client.py      # Anthropic client factory
    │   │   ├── context.py     # Prompt sections dict + assemble() + deterministic cache
    │   │   ├── subagent.py    # spawn_subagent() with fresh context
    │   │   ├── skills.py      # scan/parse YAML frontmatter → 2-layer loading
    │   │   ├── memory.py      # write/rebuild/select/load/extract/consolidate
    │   │   ├── compact.py     # L1-L4 compaction + reactive + _sanitize_pairs
    │   │   ├── recovery.py    # RecoveryState + retry_delay + with_retry + is_prompt_too_long
    │   │   ├── message_bus.py # File-based mailboxes (.mailboxes/*.jsonl)
    │   │   ├── team_protocol.py # ProtocolState + match_response
    │   │   ├── task_system.py # Task dataclass + create/claim/complete + bind to worktree
    │   │   ├── background.py  # BackgroundRunner (daemon threads)
    │   │   ├── cron.py        # CronJob + cron_matches + scheduler + queue processor
    │   │   ├── mcp.py         # MCPClient + connect_mcp + gaode HTTP handlers
    │   │   ├── worktree.py    # git worktree create/remove/keep + validation
    │   │   └── output_util.py # extract_last_assistant_text() + capture_print() ctx mgr
    │   │
    │   ├── tools/             # 20+ tools
    │   │   ├── base.py        # Tool ABC + ToolRegistry (execute param: tool_name)
    │   │   ├── bash.py        # BashTool (py310 PATH injection)
    │   │   ├── read.py / write.py / edit.py / glob.py
    │   │   ├── plan.py        # PlanTool → workspace/.plan/{name}.md
    │   │   ├── task.py        # TaskTool → spawn_subagent()
    │   │   ├── skill.py       # LoadSkillTool
    │   │   ├── task_tools.py  # CreateTask / ListTasks / GetTask / ClaimTask / CompleteTask
    │   │   ├── cron_tools.py  # ScheduleCron / ListCrons / CancelCron
    │   │   ├── team_tools.py  # SpawnTeammate (WORK/IDLE) / SendMsg / CheckInbox / Shutdown / Plan / Review
    │   │   ├── worktree_tools.py # CreateWt / RemoveWt / KeepWt
    │   │   ├── mcp_tools.py   # ConnectMCP
    │   │   └── grep.py        # (placeholder)
    │   │
    │   ├── safety/
    │   │   ├── permissions.py # permission_hook → str|None
    │   │   └── sandbox.py     # (placeholder)
    │   │
    │   ├── hooks/
    │   │   ├── manager.py     # HOOKS dict + register_hook() + trigger_hooks()
    │   │   └── builtin.py     # 6 hooks (context_inject/log/display_output/large_output/summary)
    │   │
    │   └── session/           # (placeholder)
    │
    ├── ui/
    │   ├── terminal.py        # TerminalUI class (prompt_toolkit Application)
    │   └── web/
    │       ├── server.py      # Flask SSE backend + wake poller + BTW endpoint
    │       ├── templates/index.html  # Chat bubbles + BTW panel
    │       └── static/style.css      # Dark theme
    │
    └── tests/                 # 19 test suites, all pass
```

## Key patterns

### AgentSetup
`core/agent_setup.py` contains `setup_agent(config) → AgentSession`. This is the
single entry point for both Terminal UI and Web UI. It handles: config loading,
client creation, skill scanning, directory initialization, prompt section
registration, hook registration, tool registration, and scheduler startup.

`AgentSession` is a dataclass holding: client, registry, context, bg_runner, bus,
workspace, all directories, skill_catalog, memory_index.

### Output capture
`core/output_util.py` provides two shared utilities:
- `capture_print(emit_fn)` — context manager that temporarily redirects
  `builtins.print` to a callback. Used by both TerminalUI and Web server.
- `extract_last_assistant_text(history)` — extracts the last assistant text
  response from message history.

### Terminal UI (`ui/terminal.py`)
`TerminalUI` class wraps prompt_toolkit's `Application`. Key design:
- Output area (scrollable, max 200 lines) — model streaming text appears here
- Input area (fixed bottom) — user types here, never polluted by output
- `_agent_busy` flag prevents concurrent agent_loop calls
- Wake poller (daemon thread) collects inbox/bg/cron events and triggers agent
- BTW (`?` prefix) runs independent LLM call via `_real_print` (saved at class load)

### Web UI (`ui/web/server.py`)
Flask SSE backend. Key design:
- `_get_session()` — lazy singleton AgentSession
- `_wake_events` — module-level list, poller writes, requests drain
- Each `/api/chat` request creates its own `history` (per-request isolation)
- SSE generator exits on `{"type": "done"}` message
- `_agent_busy` flag prevents concurrent execution

### Loop (`core/loop.py`)
`agent_loop()` is the main loop. Key features:
- Dynamic system prompt (cached via `json.dumps` context hash)
- Cron queue consumption at loop top
- Memory: pre-compression snapshot → compaction pipeline → load memories → LLM
- Tool pool: `assemble_tool_pool()` merges builtin + MCP tools dynamically
- Tool dispatch: `mcp__*` tools go through MCP handlers, others through registry
- End-of-turn: background collect → memory extract (from pre-compression snapshot) → consolidate

### Teammate lifecycle
Spawned via `SpawnTeammateTool`:
1. WORK: check inbox → LLM → tools (max 10 turns)
2. IDLE: `_idle_poll()` every 5s — check inbox for shutdown/plan → check
   `_scan_unclaimed()` for pending tasks → auto-claim → back to WORK
3. SHUTDOWN: 60s idle timeout or `shutdown_request` from Lead
4. bash/read/write are worktree-aware: cwd auto-switches on claim_task with
   bound worktree, resets on complete_task

### Config
`config.json` key sections:
- `system_prompt` / `sub_system_prompt` — arrays of strings (joined with \n)
- `blocked_write_paths` — directories where write_file/edit_file are blocked
- `compaction` — context_limit, keep_recent, persist_threshold, max_messages, cache_ttl_seconds
- `memory` — consolidate_threshold
- `cron` — enabled
- `recovery` — escalated_max_tokens, max_recovery_retries, max_retries, base_delay_ms, etc.
- `mcp_servers` — {gaode: {key, base_url}}
- `background` — enabled, slow_keywords

### Skills
7 skills installed in `skills/`:
| Skill | Purpose |
|-------|---------|
| deep-review | 5-phase adversarial code review (Farfield-Dev, MIT) |
| review | Local code review (bouob/coding-skills) |
| refactor | Safe refactoring + smell detection |
| diagnose | Root cause analysis |
| fix | diagnose → fix cycle |
| pr-review | PR review with parallel agents |
| frontend-design | Design guidelines (Anthropic official) |

Skills are scanned from both `skills/` and `workspace/.claude/skills/`.

### Gaode MCP
6 tools via `mcp__gaode__*` prefix: geocode, regeocode, search_poi, weather,
ip_location, district. API key in `config.json` → `mcp_servers.gaode.key`.
Uses `urllib.parse.urlencode` for Chinese character encoding. Skill at
`workspace/.claude/skills/gaode/SKILL.md`.

## Current status

| Layer    | Status |
|----------|--------|
| Surface  | Terminal UI (prompt_toolkit) + Web UI (Flask SSE) done |
| Core     | Loop (streaming+hooks+nag+compact+recovery), client, context, subagent, skills, memory, task_system, cron, mcp, worktree, background, message_bus, team_protocol, output_util done |
| Tools    | 20+ tools: all file ops, plan, task, skill, task_tools, cron_tools, team_tools, worktree_tools, mcp_tools |
| Safety   | permission_hook done; sandbox placeholder |
| Hooks    | manager + 6 builtin hooks done |
| Session  | transcript/memory placeholder (memory is in core/memory.py, not session/) |
| Config   | env + config.json (array prompts, compaction, memory, recovery, mcp_servers, background, cron) |
| Skills   | 7 skills installed (deep-review, review, refactor, diagnose, fix, pr-review, frontend-design) |
| Tests    | 19 suites, all pass |
