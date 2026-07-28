# mini-cc — A Minimal Claude Code in Python

mini-cc 是一个用于学习 AI Coding Agent 核心原理的最小化实现。项目以 Claude Code 的 5 层架构为蓝本，用 Python 从零构建一个能调用工具、执行权限检查、持久化会话的编码智能体。

## 运行

```
conda activate py310
cd src
python main.py          # 终端 UI（prompt_toolkit）
python -m ui.web.server # Web UI（Flask SSE）→ http://localhost:8765
```

## 架构

```
Surface  → Terminal UI / Web UI
Core     → Agent Loop + LLM Client + Context + Subagent + Skill + Memory
Safety   → Permission Hook + Sandbox
Hook     → PreToolUse / PostToolUse / Stop / UserPromptSubmit
Session  → Task System + Plan + Cron + Background + Team + Worktree + MCP
```

## 目录结构

```
mini-cc/
├── CLAUDE.md / README.md
├── project.toml / .env.example
├── workspace/                     # Agent 工作区
├── skills/                        # 项目级技能（7 个）
│
└── src/
    ├── main.py                    # 终端入口（~30 行，组装 + 启动 UI）
    │
    ├── config/
    │   ├── config.py              # Config dataclass（env + config.json）
    │   └── config.json            # system_prompt (array) / compaction / mcp_servers / ...
    │
    ├── agent_loop/
    │   ├── core/
    │   │   ├── agent_setup.py     # setup_agent() → AgentSession 统一组装
    │   │   ├── loop.py            # Agent 主循环（流式 SSE + 压缩 + 记忆 + 恢复）
    │   │   ├── client.py          # LLM 客户端
    │   │   ├── context.py         # System prompt 组装 + 缓存
    │   │   ├── subagent.py        # 子 Agent 引擎（上下文隔离）
    │   │   ├── skills.py          # 技能系统（frontmatter + 两层加载）
    │   │   ├── memory.py          # 记忆系统（提取 + 合并 + 索引）
    │   │   ├── compact.py         # 四层上下文压缩 + emergency
    │   │   ├── recovery.py        # 三层错误恢复 + 指数退避
    │   │   ├── message_bus.py     # 文件邮箱（Agent 间通信）
    │   │   ├── team_protocol.py   # 团队协议（request-response 状态机）
    │   │   ├── task_system.py     # 任务管理（JSON 持久化 + 依赖编排）
    │   │   ├── background.py      # 后台任务执行
    │   │   ├── cron.py            # Cron 调度器
    │   │   ├── mcp.py             # MCP 客户端 + 高德 API
    │   │   ├── worktree.py        # Worktree 隔离（git worktree）
    │   │   └── output_util.py     # 输出工具（assistant text 提取 + print 捕获）
    │   │
    │   ├── tools/                 # 20+ 工具
    │   │   ├── base.py            # Tool ABC + ToolRegistry
    │   │   ├── bash.py            # Bash（py310 PATH 自动注入）
    │   │   ├── read.py / write.py / edit.py / glob.py
    │   │   ├── plan.py            # 计划落盘 .plan/{name}.md
    │   │   ├── task.py            # 子 Agent 调度
    │   │   ├── skill.py / task_tools.py / cron_tools.py
    │   │   ├── team_tools.py      # Team + 协议（idle loop + auto-claim）
    │   │   ├── worktree_tools.py  # create / remove / keep worktree
    │   │   └── mcp_tools.py       # connect_mcp
    │   │
    │   ├── safety/
    │   │   ├── permissions.py     # 受保护目录写入拦截
    │   │   └── sandbox.py         # (placeholder)
    │   │
    │   ├── hooks/
    │   │   ├── manager.py         # HOOKS + register/trigger
    │   │   └── builtin.py         # 6 个内置 hook
    │   │
    │   └── session/               # (placeholder)
    │
    ├── ui/
    │   ├── terminal.py            # 终端 UI（prompt_toolkit Application）
    │   └── web/
    │       ├── server.py          # Flask SSE 后端
    │       ├── templates/index.html  # 聊天气泡 UI
    │       └── static/style.css   # 暗色主题
    │
    └── tests/                     # 19 个测试套件，全部通过
        ├── test_tools.py (29)     ├── test_compact.py (21)
        ├── test_plan.py (15)      ├── test_cron.py (15)
        ├── test_permissions (13)  ├── test_hooks.py (12)
        ├── test_recovery.py (11)  ├── test_skills.py (11)
        ├── test_context.py (10)   ├── test_subagent.py (10)
        ├── test_mcp.py (9)        ├── test_worktree.py (9)
        ├── test_background.py (8) ├── test_autonomous.py (7)
        ├── test_message_bus (7)   ├── test_task_system (7)
        ├── test_team_protocol (7) ├── test_memory.py (6)
        └── test_stream.py (3)
```

## 核心功能

| 功能 | 说明 |
|------|------|
| **Agent Loop** | 流式 SSE + 上下文压缩 (L1-L4) + 记忆系统 + 三层错误恢复 |
| **工具系统** | 20+ 工具：文件操作 / 计划 / 子Agent / 任务 / Cron / Team / Worktree / MCP |
| **Plan** | 任务计划落盘为 Markdown，3 轮未更新自动 nag 提醒 |
| **Subagent** | 上下文隔离子 Agent，最多 30 轮，摘要返回 |
| **Task System** | 结构化任务 + JSON 持久化 + blockedBy 依赖编排 + auto-claim |
| **Team** | MessageBus 文件邮箱 + spawn_teammate 自主 Agent + shutdown/plan 协议 |
| **Cron** | 5 字段 cron 表达式 + daemon 调度线程 + queue processor 自动唤醒 |
| **Background** | daemon 线程执行慢任务（pip install 等），完成后通知注入 |
| **Worktree** | git worktree 文件系统沙箱 + 任务绑定 + 安全删除 |
| **Skill** | YAML frontmatter + 两层按需加载（catalog ~100t + 完整 ~2000t） |
| **Memory** | 文件式记忆 + LLM 提取 + 合并去重 + timeline-aware L2 压缩 |
| **MCP** | HTTP MCPClient + 高德 6 个工具（geocode/search/weather/...）|
| **Error Recovery** | max_tokens 升级 / prompt_too_long reactive / 429/529 指数退避 |
| **BTW** | `? query` 旁路提问——独立 LLM 调用，不污染主历史 |
| **Web UI** | Flask SSE 后端 + 聊天气泡前端 + 旁路提问面板 |

## Skills

7 个已安装技能：

| 技能 | 用途 |
|------|------|
| deep-review | 5 阶段对抗性代码审查 |
| review | 本地代码变更审查 |
| refactor | 安全重构 + 坏味道检测 |
| diagnose | 根因分析 |
| fix | diagnose → Red → Green → Refactor |
| pr-review | PR 审查（并行子 Agent） |
| frontend-design | 前端设计规范 |

## 参考

- [Claude Code 架构深度分析](https://github.com/Windy3f3f3f3f/how-claude-code-works)
