"""终端 UI —— 参照 s20：主线程 input() + agent_loop，daemon 线程管 cron/inbox。"""

import threading
import time

from agent_loop.core.agent_setup import AgentSession
from agent_loop.core.loop import agent_loop
from agent_loop.core import cron as cron_module
from agent_loop.tools.team_tools import consume_lead_inbox


PROMPT = "\033[36mmini-cc >> \033[0m"


class TerminalUI:
    """简单 REPL：主线程跑一切，daemon 线程仅做 cron/inbox 后台收集。"""

    def __init__(self, session: AgentSession):
        self.s = session
        self.history: list[dict] = []
        self._lock = threading.RLock()
        self._running = False

    def _run_agent(self):
        agent_loop(
            client=self.s.client, model=self.s.config.model,
            context=self.s.context, messages=self.history,
            registry=self.s.registry,
            max_tokens=self.s.config.max_tokens,
            transcript_dir=self.s.transcript_dir,
            results_dir=self.s.results_dir,
            memory_dir=self.s.memory_dir,
            context_limit=self.s.config.compaction.get("context_limit", 50000),
            keep_recent=self.s.config.compaction.get("keep_recent", 3),
            persist_threshold=self.s.config.compaction.get("persist_threshold", 30000),
            max_messages=self.s.config.compaction.get("max_messages", 50),
            max_reactive_retries=self.s.config.compaction.get("max_reactive_retries", 1),
            cache_ttl_seconds=self.s.config.compaction.get("cache_ttl_seconds", 300),
            consolidate_threshold=self.s.config.memory.get("consolidate_threshold", 10),
            recovery=self.s.config.recovery,
            background_runner=self.s.bg_runner,
        )

    def _start_pollers(self):
        """daemon 线程：每秒检查 inbox + cron，有结果直接写入 history。"""
        def _poll():
            while self._running:
                time.sleep(1)
                parts = []
                inbox = consume_lead_inbox(self.s.bus, route_protocol=True)
                if inbox:
                    lines = [f"From {m['from']}: {m['content'][:200]}" for m in inbox]
                    parts.append("[Inbox]\n" + "\n".join(lines))
                bg = self.s.bg_runner.collect()
                parts.extend(bg)
                cron_jobs = cron_module.consume_cron_queue()
                for job in cron_jobs:
                    parts.append(f"[Scheduled] {job.prompt}")
                if parts:
                    with self._lock:
                        self.history.append({"role": "user", "content": "\n".join(parts)})
                    print(f"\n\033[33m[wake] {len(inbox)} inbox + {len(bg)} bg "
                          f"+ {len(cron_jobs)} cron\033[0m")
        threading.Thread(target=_poll, daemon=True).start()

    def run(self):
        self._running = True
        self._start_pollers()

        try:
            while True:
                try:
                    line = input(PROMPT)
                except (EOFError, KeyboardInterrupt):
                    break

                stripped = line.strip()
                if stripped.lower() in ("q", "exit"):
                    break
                if not stripped:
                    continue

                if stripped.startswith("?"):
                    self._btw(stripped[1:].strip())
                    continue

                with self._lock:
                    self.history.append({"role": "user", "content": stripped})
                self._run_agent()
                print()
        finally:
            self._running = False
            print("\nbye.")

    def _btw(self, query: str):
        if not self.history:
            print("(no context for btw)")
            return
        print(f"\033[36m[btw] {query}\033[0m")
        ctx_msgs = [{"role": "user", "content": query}]
        try:
            with self.s.client.messages.stream(
                model=self.s.config.model,
                system="Answer concisely. No tools.",
                messages=ctx_msgs, max_tokens=400,
            ) as s:
                for t in s.text_stream:
                    print(t, end="", flush=True)
                s.get_final_message()
            print()
        except Exception as e:
            print(f"[btw error] {e}")
