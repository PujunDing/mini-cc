"""MessageBus —— 文件邮箱系统，多 Agent 通信。

每个 agent 一个 .jsonl 收件箱，存储在 workspace/.mailboxes/ 下。

send: 追加一行 JSON 到收件人文件
read_inbox: 读全部消息后删除文件（破坏性读）
peek: 非破坏性检查是否有未读消息
"""

import json
import time
from pathlib import Path


class MessageBus:
    """文件邮箱：send 追加，read 删除，peek 只读不删。"""

    def __init__(self, mail_dir: Path):
        self._dir = mail_dir
        self._dir.mkdir(parents=True, exist_ok=True)

    def send(self, from_agent: str, to_agent: str, content: str,
             msg_type: str = "message", metadata: dict | None = None) -> None:
        msg = {
            "from": from_agent, "to": to_agent,
            "content": content, "type": msg_type,
            "ts": time.time(),
            "metadata": metadata or {},
        }
        inbox = self._dir / f"{to_agent}.jsonl"
        with open(inbox, "a", encoding="utf-8") as f:
            f.write(json.dumps(msg, ensure_ascii=False) + "\n")
        print(f"  \033[33m[bus] {from_agent} -> {to_agent}: "
              f"({msg_type}) {content[:50]}\033[0m")

    def read_inbox(self, agent: str) -> list[dict]:
        """读全部消息后删除文件（破坏性读）。"""
        inbox = self._dir / f"{agent}.jsonl"
        if not inbox.exists():
            return []
        lines = inbox.read_text(encoding="utf-8").splitlines()
        msgs = [json.loads(line) for line in lines if line.strip()]
        inbox.unlink()
        return msgs

    def peek(self, agent: str) -> bool:
        """非破坏性：检查是否有未读消息。"""
        inbox = self._dir / f"{agent}.jsonl"
        return inbox.exists() and inbox.stat().st_size > 0
