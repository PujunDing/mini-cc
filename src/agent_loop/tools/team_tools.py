"""团队协作工具 —— spawn / send / check_inbox / request_shutdown / request_plan / review_plan。

协议工具: request_shutdown / request_plan / review_plan (Lead 端)
Teammate 工具: submit_plan
"""

import json
import threading
import time
from pathlib import Path

from anthropic import Anthropic

from agent_loop.core import team_protocol as proto
from agent_loop.core.message_bus import MessageBus
from agent_loop.tools.base import Tool


# ═══════════════════════════════════════════════════════════
#  统一收件箱消费（Lead 端）
# ═══════════════════════════════════════════════════════════

def consume_lead_inbox(bus: MessageBus, route_protocol: bool = True) -> list[dict]:
    """读 Lead 收件箱。先路由协议响应，再返回所有消息。"""
    msgs = bus.read_inbox("lead")
    if not msgs:
        return []
    if route_protocol:
        for msg in msgs:
            meta = msg.get("metadata", {})
            req_id = meta.get("request_id", "")
            msg_type = msg.get("type", "")
            if req_id and msg_type.endswith("_response"):
                proto.match_response(msg_type, req_id, meta.get("approve", False))
    return msgs


# ═══════════════════════════════════════════════════════════
#  WORK/IDLE 生命周期辅助函数
# ═══════════════════════════════════════════════════════════

_IDLE_POLL_INTERVAL = 5
_IDLE_TIMEOUT = 60


def _scan_unclaimed(tasks_dir: Path) -> list[dict]:
    """找 status=pending & owner=None & 依赖全部完成的未认领任务。"""
    from agent_loop.core.task_system import can_start as _can_start
    unclaimed = []
    if not tasks_dir.exists():
        return unclaimed
    for f in sorted(tasks_dir.glob("task_*.json")):
        t = __import__('json').loads(f.read_text(encoding="utf-8"))
        if (t.get("status") == "pending"
                and not t.get("owner")
                and _can_start(t["id"], tasks_dir)):
            unclaimed.append(t)
    return unclaimed


def _idle_poll(name: str, messages: list, role: str, bus, tasks_dir,
               sub_registry) -> str:
    """IDLE 阶段：每 5s 检查 inbox / 任务板。返回 'work'/'shutdown'/'timeout'。"""
    for _ in range(_IDLE_TIMEOUT // _IDLE_POLL_INTERVAL):
        time.sleep(_IDLE_POLL_INTERVAL)

        # 检查 inbox
        inbox = bus.read_inbox(name)
        if inbox:
            for msg in inbox:
                if msg.get("type") == "shutdown_request":
                    req_id = msg.get("metadata", {}).get("request_id", "")
                    bus.send(name, "lead", "Shutting down gracefully.",
                             "shutdown_response",
                             {"request_id": req_id, "approve": True})
                    print(f"  \033[35m[protocol] {name} approved shutdown "
                          f"in idle ({req_id})\033[0m")
                    return "shutdown"
            # 非协议消息 → 注入并回到 WORK
            non_proto = [m for m in inbox
                         if m.get("type") not in ("shutdown_request", "plan_approval_response")]
            if non_proto:
                messages.append({"role": "user",
                    "content": "<inbox>" + json.dumps(non_proto) + "</inbox>"})
                print(f"  \033[36m[idle] {name} found inbox messages\033[0m")
                return "work"

        # 扫描任务板
        unclaimed = _scan_unclaimed(tasks_dir)
        if unclaimed:
            from agent_loop.core.task_system import claim_task as _claim
            task = unclaimed[0]
            result = _claim(task["id"], tasks_dir, owner=name)
            if "Claimed" in result:
                wt_info = ""
                if task.get("worktree"):
                    wt_path = tasks_dir.parent / ".worktrees" / task["worktree"]
                    wt_info = f"\nWork directory: {wt_path}"
                messages.append({"role": "user",
                    "content": f"<auto-claimed>Task {task['id']}: "
                               f"{task['subject']}{wt_info}</auto-claimed>"})
                print(f"  \033[32m[idle] {name} auto-claimed: "
                      f"{task['subject']}\033[0m")
                return "work"

    print(f"  \033[31m[idle] {name} timeout ({_IDLE_TIMEOUT}s)\033[0m")
    return "timeout"
    """读 Lead 收件箱。先路由协议响应，再返回所有消息。"""
    msgs = bus.read_inbox("lead")
    if not msgs:
        return []
    if route_protocol:
        for msg in msgs:
            meta = msg.get("metadata", {})
            req_id = meta.get("request_id", "")
            msg_type = msg.get("type", "")
            if req_id and msg_type.endswith("_response"):
                proto.match_response(msg_type, req_id, meta.get("approve", False))
    return msgs


# ═══════════════════════════════════════════════════════════
#  SpawnTeammateTool（idle loop + 协议 dispatch）
# ═══════════════════════════════════════════════════════════

_active_teammates: dict[str, bool] = {}


class SpawnTeammateTool(Tool):
    name = "spawn_teammate"
    description = "Launch a teammate agent in a background thread."
    input_schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "role": {"type": "string"},
            "prompt": {"type": "string"},
        },
        "required": ["name", "role", "prompt"],
    }

    def __init__(self, client: Anthropic, model: str, workspace: Path,
                 bus: MessageBus, max_turns: int = 10):
        self._client = client
        self._model = model
        self._workspace = workspace
        self._bus = bus
        self._max_turns = max_turns

    def execute(self, name: str, role: str, prompt: str, **kwargs) -> str:
        global _active_teammates
        if name in _active_teammates:
            return f"Teammate '{name}' already exists"

        system = (
            f"You are '{name}', a {role}. "
            f"Use tools to complete tasks. "
            f"Send results via send_message to 'lead'. "
            f"Use submit_plan when the Lead asks for a plan. "
            f"Check inbox for protocol messages (shutdown_request, etc)."
        )
        bus = self._bus
        client = self._client
        model = self._model
        workspace = self._workspace

        def _handle_inbox(name_: str, msg: dict, messages: list) -> bool:
            """Dispatch 协议消息。返回 True 表示 teammate 应停止。"""
            msg_type = msg.get("type", "message")
            meta = msg.get("metadata", {})
            req_id = meta.get("request_id", "")

            if msg_type == "shutdown_request":
                bus.send(name_, "lead", "Shutting down gracefully.",
                         "shutdown_response", {"request_id": req_id, "approve": True})
                print(f"  \033[35m[protocol] {name_} approved shutdown ({req_id})\033[0m")
                return True

            if msg_type == "plan_approval_response":
                if meta.get("approve", False):
                    messages.append({"role": "user", "content": "[Plan approved] Proceed."})
                else:
                    messages.append({"role": "user",
                        "content": f"[Plan rejected] Feedback: {msg['content']}"})
            return False

        def run():
            messages = [{"role": "user", "content": prompt}]
            tasks_dir = workspace.parent / "workspace" / ".tasks"
            if not tasks_dir.exists():
                tasks_dir = workspace / ".tasks"
            worktrees_dir = workspace / ".worktrees"
            wt_ctx = {"path": None}

            def _wt_cwd() -> Path | None:
                p = wt_ctx["path"]
                return Path(p) if p else None

            sub_registry = _build_teammate_registry(
                workspace, bus, name, tasks_dir, worktrees_dir, wt_ctx)

            # WORK → IDLE 外层循环
            while True:
                # Identity re-injection: 压缩后 messages 只剩摘要时提醒自己是谁
                if len(messages) <= 3:
                    messages.insert(0, {"role": "user",
                        "content": f"<identity>You are '{name}', role: {role}. "
                                   f"Continue your work.</identity>"})

                # ── WORK 阶段 ──
                should_shutdown = False
                for _turn in range(self._max_turns):
                    inbox = bus.read_inbox(name)
                    proto_stop = False
                    non_proto = []
                    for msg in inbox:
                        if msg.get("type") in ("shutdown_request", "plan_approval_response"):
                            proto_stop = _handle_inbox(name, msg, messages)
                            if proto_stop:
                                break
                        elif msg.get("type") == "message":
                            non_proto.append(msg)
                    if proto_stop:
                        should_shutdown = True
                        break
                    if non_proto:
                        messages.append({"role": "user",
                            "content": "<inbox>" + json.dumps(non_proto) + "</inbox>"})

                    try:
                        response = client.messages.create(
                            model=model, system=system, messages=messages[-20:],
                            tools=sub_registry.get_definitions(), max_tokens=8000)
                    except Exception:
                        break
                    messages.append({"role": "assistant", "content": response.content})
                    if response.stop_reason != "tool_use":
                        break
                    results = []
                    for block in response.content:
                        if block.type == "tool_use":
                            output = sub_registry.execute(block.name, **block.input)
                            results.append({"type": "tool_result",
                                            "tool_use_id": block.id, "content": str(output)})
                    messages.append({"role": "user", "content": results})

                if should_shutdown:
                    break

                # ── IDLE 阶段 ──
                idle_result = _idle_poll(name, messages, role, bus, tasks_dir, sub_registry)
                if idle_result == "shutdown":
                    break
                if idle_result == "timeout":
                    break
                # idle_result == "work" → 回到 WORK

            # 发最终摘要
            from agent_loop.core.subagent import _extract_text
            summary = "Done."
            for msg in reversed(messages):
                if msg["role"] == "assistant":
                    text = _extract_text(msg.get("content", ""))
                    if text.strip():
                        summary = text
                        break
            bus.send(name, "lead", summary, "result")
            _active_teammates.pop(name, None)
            print(f"  \033[32m[teammate] {name} finished\033[0m")

        _active_teammates[name] = True
        threading.Thread(target=run, daemon=True).start()
        print(f"  \033[36m[teammate] {name} spawned as {role}\033[0m")
        return f"Teammate '{name}' spawned as {role}"


# ═══════════════════════════════════════════════════════════
#  Lead 协议工具
# ═══════════════════════════════════════════════════════════

class RequestShutdownTool(Tool):
    name = "request_shutdown"
    description = "Request a teammate to shut down gracefully."
    input_schema = {
        "type": "object",
        "properties": {"teammate": {"type": "string"}},
        "required": ["teammate"],
    }

    def __init__(self, bus: MessageBus):
        self._bus = bus

    def execute(self, teammate: str, **kwargs) -> str:
        req_id = proto.new_request_id()
        proto.pending_requests[req_id] = proto.ProtocolState(
            request_id=req_id, type="shutdown", sender="lead",
            target=teammate, status="pending", payload="")
        self._bus.send("lead", teammate, "Please shut down gracefully.",
                       "shutdown_request", {"request_id": req_id})
        print(f"  \033[35m[protocol] shutdown_request -> {teammate} ({req_id})\033[0m")
        return f"Shutdown request sent to {teammate} (req: {req_id})"


class RequestPlanTool(Tool):
    name = "request_plan"
    description = "Ask a teammate to submit a plan for review."
    input_schema = {
        "type": "object",
        "properties": {
            "teammate": {"type": "string"},
            "task": {"type": "string"},
        },
        "required": ["teammate", "task"],
    }

    def __init__(self, bus: MessageBus):
        self._bus = bus

    def execute(self, teammate: str, task: str, **kwargs) -> str:
        self._bus.send("lead", teammate,
                       f"Please submit a plan for: {task}", "message")
        return f"Asked {teammate} to submit a plan for: {task}"


class ReviewPlanTool(Tool):
    name = "review_plan"
    description = "Approve or reject a submitted plan by request_id."
    input_schema = {
        "type": "object",
        "properties": {
            "request_id": {"type": "string"},
            "approve": {"type": "boolean"},
            "feedback": {"type": "string"},
        },
        "required": ["request_id", "approve"],
    }

    def __init__(self, bus: MessageBus):
        self._bus = bus

    def execute(self, request_id: str, approve: bool,
                feedback: str = "", **kwargs) -> str:
        state = proto.pending_requests.get(request_id)
        if not state:
            return f"Request {request_id} not found"
        if state.status != "pending":
            return f"Request {request_id} already {state.status}"
        state.status = "approved" if approve else "rejected"
        self._bus.send("lead", state.sender,
                       feedback or ("Approved" if approve else "Rejected"),
                       "plan_approval_response",
                       {"request_id": request_id, "approve": approve})
        status = "approved" if approve else "rejected"
        print(f"  \033[32m[protocol] plan {status} ({request_id})\033[0m")
        return f"Plan {status} ({request_id})"


# ═══════════════════════════════════════════════════════════
#  SendMessage / CheckInbox（不变核心，CheckInbox 用 consume_lead_inbox）
# ═══════════════════════════════════════════════════════════

class SendMessageTool(Tool):
    name = "send_message"
    description = "Send a message to a teammate via MessageBus."
    input_schema = {
        "type": "object",
        "properties": {
            "to": {"type": "string"},
            "content": {"type": "string"},
        },
        "required": ["to", "content"],
    }

    def __init__(self, bus: MessageBus, agent_name: str = "lead"):
        self._bus = bus
        self._name = agent_name

    def execute(self, to: str, content: str, **kwargs) -> str:
        self._bus.send(self._name, to, content)
        return f"Sent to {to}"


class CheckInboxTool(Tool):
    name = "check_inbox"
    description = "Check Lead's inbox. Routes protocol responses automatically."
    input_schema = {"type": "object", "properties": {}, "required": []}

    def __init__(self, bus: MessageBus):
        self._bus = bus

    def execute(self, **kwargs) -> str:
        msgs = consume_lead_inbox(self._bus, route_protocol=True)
        if not msgs:
            return "(inbox empty)"
        lines = []
        for m in msgs:
            meta = m.get("metadata", {})
            req_id = meta.get("request_id", "")
            tag = f" [{m['type']} req:{req_id}]" if req_id else f" [{m['type']}]"
            lines.append(f"  [{m['from']}]{tag} {m['content'][:200]}")
        return "\n".join(lines)


# ═══════════════════════════════════════════════════════════
#  工具集构建
# ═══════════════════════════════════════════════════════════

def _teammate_submit_plan(bus: MessageBus, name: str, plan: str) -> str:
    """Teammate 提交计划给 Lead 审批。"""
    req_id = proto.new_request_id()
    proto.pending_requests[req_id] = proto.ProtocolState(
        request_id=req_id, type="plan_approval", sender=name,
        target="lead", status="pending", payload=plan)
    bus.send(name, "lead", plan, "plan_approval_request",
             {"request_id": req_id})
    return f"Plan submitted ({req_id}). Waiting for approval..."


def _build_teammate_registry(workspace: Path, bus: MessageBus, name: str,
                              tasks_dir: Path | None = None,
                              worktrees_dir: Path | None = None,
                              wt_ctx: dict | None = None):
    """为 Teammate 构建工具集（bash/read/write + task tools + worktree-aware）。"""
    from agent_loop.tools.base import ToolRegistry
    from agent_loop.tools.bash import BashTool
    from agent_loop.tools.read import ReadTool
    from agent_loop.tools.write import WriteTool

    wt_ctx = wt_ctx or {"path": None}

    def _wt_path() -> Path | None:
        p = wt_ctx.get("path")
        return Path(p) if p else None

    class TeammateSendMsgTool(Tool):
        name = "send_message"
        description = "Send a message to another agent."
        input_schema = {
            "type": "object",
            "properties": {"to": {"type": "string"}, "content": {"type": "string"}},
            "required": ["to", "content"],
        }

        def execute(self, to: str, content: str, **kw) -> str:
            bus.send(name, to, content)
            return "Sent"

    class SubmitPlanTool(Tool):
        name = "submit_plan"
        description = "Submit a plan for Lead approval."
        input_schema = {
            "type": "object", "properties": {"plan": {"type": "string"}},
            "required": ["plan"],
        }

        def execute(self, plan: str, **kw) -> str:
            return _teammate_submit_plan(bus, name, plan)

    # Worktree-aware 版本：cwd 优先用 worktree 路径
    class WtBashTool(BashTool):
        def execute(self, command: str, **kw) -> str:
            wtp = _wt_path()
            if wtp:
                self._workspace = wtp
            return super().execute(command, **kw)

    class WtReadTool(ReadTool):
        def execute(self, path: str, limit: int | None = None, **kw) -> str:
            wtp = _wt_path()
            if wtp:
                self._workspace = wtp
            return super().execute(path, limit, **kw)

    class WtWriteTool(WriteTool):
        def execute(self, path: str, content: str, **kw) -> str:
            wtp = _wt_path()
            if wtp:
                self._workspace = wtp
            return super().execute(path, content, **kw)

    r = ToolRegistry()
    r.register(WtBashTool(workspace=workspace))
    r.register(WtReadTool(workspace=workspace))
    r.register(WtWriteTool(workspace=workspace))

    # Task tools (仅当 tasks_dir 存在时)
    if tasks_dir and tasks_dir.exists():
        from agent_loop.core import task_system as ts

        class TmListTasks(Tool):
            name = "list_tasks"
            description = "List all tasks on the board."
            input_schema = {"type": "object", "properties": {}, "required": []}

            def execute(self2, **kw) -> str:
                tasks = ts.list_tasks(tasks_dir)
                if not tasks:
                    return "No tasks."
                return "\n".join(
                    f"  {t.id}: {t.subject} [{t.status}]" for t in tasks)

        class TmClaimTask(Tool):
            name = "claim_task"
            description = "Claim a pending task."
            input_schema = {
                "type": "object",
                "properties": {"task_id": {"type": "string"}},
                "required": ["task_id"],
            }

            def execute(self2, task_id: str, **kw) -> str:
                result = ts.claim_task(task_id, tasks_dir, owner=name)
                if "Claimed" in result and worktrees_dir:
                    task = ts.load_task(task_id, tasks_dir)
                    if task.worktree:
                        wt_ctx["path"] = str(worktrees_dir / task.worktree)
                    else:
                        wt_ctx["path"] = None
                return result

        class TmCompleteTask(Tool):
            name = "complete_task"
            description = "Mark an in-progress task as completed."
            input_schema = {
                "type": "object",
                "properties": {"task_id": {"type": "string"}},
                "required": ["task_id"],
            }

            def execute(self2, task_id: str, **kw) -> str:
                result = ts.complete_task(task_id, tasks_dir)
                wt_ctx["path"] = None
                return result

        r.register(TmListTasks())
        r.register(TmClaimTask())
        r.register(TmCompleteTask())

    r.register(TeammateSendMsgTool())
    r.register(SubmitPlanTool())
    return r
