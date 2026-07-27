# mini-cc — A Minimal Claude Code in Python

mini-cc 是一个用于学习 AI Coding Agent 核心原理的最小化实现。项目以 Claude Code 的 5 层架构为蓝本，用 Python 从零构建一个能调用工具、执行权限检查、持久化会话的编码智能体。

## 架构概览

项目采用与 Claude Code 对应的 5 层模块化架构：

```
Surface（入口层）   →  CLI 入口 + 终端 UI 渲染
Core（核心层）      →  Agent Loop 主循环 + LLM 客户端 + 上下文组装 + Subagent + Skill
Safety（安全层）    →  deny-first 权限引擎 + 命令沙箱
Hook（钩子层）      →  PreToolUse / PostToolUse 生命周期拦截
Session（状态层）   →  JSONL 对话持久化 + 文件式记忆
```

运行环境 conda 下的 py310：

```
conda activate py310
```

所有入口汇聚到同一个 `agent_loop`，不设意图分类器、任务路由器或规划/执行分离——模型自身决定何时调用工具、调用哪个工具、何时结束。

## 目录结构

```
mini-cc/
├── CLAUDE.md
├── README.md
├── project.toml               # 项目元数据与依赖
├── .env.example               # 环境变量模板
├── workspace/                 # Agent 默认工作区
├── skills/                    # 项目级技能目录
│   └── {skill-name}/
│       └── SKILL.md
│
└── src/
    ├── main.py                # CLI 入口（REPL + 组件装配 + hook 注册）
    │
    ├── config/                # ── 共享配置 ──
    │   ├── config.py          #   从 env + config.json 加载
    │   └── config.json        #   system_prompt (数组) / max_tokens / blocked_write_paths
    │
    ├── agent_loop/            # ── 核心包 ──
    │   ├── core/              #   核心层
    │   │   ├── loop.py        #     Agent 主循环（流式 SSE + hook 触发 + nag 提醒）
    │   │   ├── client.py      #     LLM 客户端封装
    │   │   ├── context.py     #     上下文组装（模板 + skill catalog）
    │   │   ├── subagent.py    #     子 Agent 引擎（上下文隔离 + 工具裁剪）
    │   │   └── skills.py      #     技能系统（frontmatter 解析 + 两层加载）
    │   │
    │   ├── tools/             #   工具层（8 个工具）
    │   │   ├── __init__.py    #     safe_path() 共享工具
    │   │   ├── base.py        #     Tool 基类 + ToolRegistry
    │   │   ├── bash.py        #     Bash 命令执行
    │   │   ├── read.py        #     文件读取
    │   │   ├── write.py       #     文件写入
    │   │   ├── edit.py        #     精确字符串替换编辑
    │   │   ├── glob.py        #     文件名模式匹配
    │   │   ├── plan.py        #     计划管理（落盘 .plan/{name}.md）
    │   │   ├── task.py        #     子 Agent 调度
    │   │   ├── skill.py       #     技能加载
    │   │   └── grep.py        #     （占位）
    │   │
    │   ├── safety/            #   安全层
    │   │   ├── permissions.py #     permission_hook（受保护目录写入拦截）
    │   │   └── sandbox.py     #     （占位）
    │   │
    │   ├── hooks/             #   钩子层（6 个 hook）
    │   │   ├── manager.py     #     HOOKS 注册表 + register_hook() + trigger_hooks()
    │   │   └── builtin.py     #     context_inject / log / display_output / large_output / summary
    │   │
    │   └── session/           #   状态层
    │       ├── transcript.py  #     （占位）
    │       └── memory.py      #     （占位）
    │
    ├── ui/                    # ── 终端 UI ──
    │   └── console.py         #   （占位）
    │
    └── tests/                 # ── 测试（90 项全部通过） ──
        ├── test_stream.py     #   流式 SSE 测试 (3)
        ├── test_tools.py      #   工具测试 (29)
        ├── test_permissions.py #  权限测试 (13)
        ├── test_hooks.py      #   Hook 系统测试 (12)
        ├── test_plan.py       #   计划工具测试 (15)
        ├── test_subagent.py   #   子 Agent 测试 (10)
        ├── test_skills.py     #   技能系统测试 (11)
        └── test_loop.py       #   （占位）
```

## 核心设计决策

| 决策 | 说明 |
|------|------|
| **单线程主循环，非多 Agent 集群** | 复杂的涌现行为来自良好设计的约束，而非大量 Agent 协作 |
| **模型驱动工具选择，非硬编码路由** | Claude 的推理替代手写启发式规则 |
| **扁平消息历史** | 调试与状态管理简单直接 |
| **deny-first 权限模型** | 最严格规则始终胜出 |
| **Hook 生命周期注入** | 权限/日志/告警/统计全部 hooks 化，loop 核心不动 |
| **Subagent 上下文隔离** | 重复的工具密集工作扔到子 Agent，主 Agent 只收摘要 |
| **Skill 两层加载** | catalog 始终注入 prompt（~100 tokens），完整内容按需加载 |
| **Config 数组化** | system_prompt 用字符串数组，逐条编辑无需改 Python 代码 |

## 分阶段实施路线

### Phase 1 — 最小可运行 Agent Loop ✅
- `main.py` — CLI 入口
- `core/loop.py` — Agent 主循环
- `core/client.py` — LLM 客户端
- `tools/base.py` — Tool 基类 + Registry
- `tools/bash.py` — Bash 工具

### Phase 2 — 配置与 UI ✅
- `config/config.py` + `config.json` — 统一配置
- 流式 SSE 输出
- 终端回显 + token 用量显示

### Phase 3 — 安全与钩子 ✅
- `safety/permissions.py` — permission_hook
- `hooks/manager.py` + `builtin.py` — 6 个 hook

### Phase 4 — 计划 + Subagent + Skill ✅
- `tools/plan.py` — 计划任务落盘 .plan/{name}.md
- `core/subagent.py` + `tools/task.py` — 上下文隔离子 Agent
- `core/skills.py` + `tools/skill.py` — 两层按需加载

### Phase 5 — 工具扩展 ✅
- `tools/read.py` / `write.py` / `edit.py` / `glob.py`

### Phase 6 — 测试覆盖 ✅
- 7 个测试文件，90 项测试全部通过

异常处理三种，第一种是提示词过长，这个在前面的prompt too long 直接reactive compact保留五条然后做激进的压缩。
第二种429，被限流了，这个就再尝试做retry做指数级退避，换模型一样的限流
第三种529服务端承受不住，也是指数退让，退让3次就换，更换小模型

## 参考

- [Claude Code 架构深度分析](https://github.com/Windy3f3f3f3f/how-claude-code-works)
- [Claude Code Agent Architecture (ZenML)](https://www.zenml.io/llmops-database/claude-code-agent-architecture-single-threaded-master-loop-for-autonomous-coding)
