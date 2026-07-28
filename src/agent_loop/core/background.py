"""后台任务执行 —— daemon 线程 + 通知注入。

模型通过 run_in_background 参数或自动启发式触发:
  1. 模型显式: tool_input["run_in_background"] = True
  2. 自动: 命令含 install/build/test/deploy/compile 等慢操作关键词

后台任务在 daemon 线程中执行，agent loop 不被阻塞。
完成时以 <task_notification> 格式注入下一轮消息历史。
"""

import threading

_BG_COUNTER = 0


class BackgroundRunner:
    """后台任务调度器。"""

    def __init__(self, slow_keywords: list[str] | None = None):
        self._bg_counter = 0
        self.tasks: dict[str, dict] = {}     # bg_id → {tool_use_id, command, status}
        self.results: dict[str, str] = {}    # bg_id → output
        self._lock = threading.Lock()
        self._slow_keywords = slow_keywords or [
            "install", "build", "test", "deploy", "compile",
            "docker build", "pip install", "npm install",
            "cargo build", "pytest", "make",
        ]

    def is_slow(self, tool_name: str, tool_input: dict) -> bool:
        """判断命令是否适合后台执行。"""
        if tool_name != "bash":
            return False
        if tool_input.get("run_in_background"):
            return True
        cmd = tool_input.get("command", "").lower()
        return any(kw in cmd for kw in self._slow_keywords)

    def dispatch(self, tool_name: str, tool_input: dict,
                 executor) -> str:
        """启 daemon 线程执行工具，返回 bg_id。"""
        self._bg_counter += 1
        bg_id = f"bg_{self._bg_counter:04d}"
        cmd = tool_input.get("command", tool_input.get("description", tool_name))

        def worker():
            result = executor(tool_name, tool_input)
            with self._lock:
                self.tasks[bg_id]["status"] = "completed"
                self.results[bg_id] = result

        with self._lock:
            self.tasks[bg_id] = {
                "tool_use_id": tool_input.get("_tool_use_id", ""),
                "command": str(cmd),
                "status": "running",
            }
        t = threading.Thread(target=worker, daemon=True)
        t.start()
        print(f"  \033[33m[background] dispatched {bg_id}: {str(cmd)[:50]}\033[0m")
        return bg_id

    def collect(self) -> list[str]:
        """收集已完成的后台任务，返回 <task_notification> 格式通知列表。"""
        with self._lock:
            ready = [bid for bid, t in self.tasks.items()
                     if t["status"] == "completed"]
        notifications = []
        for bg_id in ready:
            with self._lock:
                task = self.tasks.pop(bg_id)
                output = self.results.pop(bg_id, "")
            summary = output[:200] if len(output) > 200 else output
            notifications.append(
                f"<task_notification>\n"
                f"  <task_id>{bg_id}</task_id>\n"
                f"  <status>completed</status>\n"
                f"  <command>{task['command']}</command>\n"
                f"  <summary>{summary}</summary>\n"
                f"</task_notification>"
            )
            print(f"  \033[32m[background done] {bg_id}: "
                  f"{task['command'][:40]} ({len(output)} chars)\033[0m")
        return notifications

    def has_pending(self) -> bool:
        """非破坏性：检查是否有已完成的后台任务等待收集。"""
        with self._lock:
            return any(t["status"] == "completed" for t in self.tasks.values())

    def has_running(self) -> bool:
        """非破坏性：检查是否有正在运行的后台任务。"""
        with self._lock:
            return any(t["status"] == "running" for t in self.tasks.values())
