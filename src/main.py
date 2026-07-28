#!/usr/bin/env python3
"""mini-cc CLI 入口。

用法:  cd mini-cc/src && python main.py
"""

import os
import sys

# Windows 终端 UTF-8 编码修复
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# readline: fix Backspace / Chinese input on all platforms
try:
    import readline
    readline.parse_and_bind("set bind-tty-special-chars off")
    readline.parse_and_bind("set input-meta on")
    readline.parse_and_bind("set output-meta on")
    readline.parse_and_bind("set convert-meta off")
except ImportError:
    pass

_src_dir = os.path.dirname(os.path.abspath(__file__))
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from agent_loop.core.agent_setup import setup_agent
from agent_loop.core.skills import get_skill_count
from agent_loop.core.memory import read_memory_index


def main():
    session = setup_agent()

    print("mini-cc: Agent Loop")
    print(f"  model   : {session.config.model}")
    print(f"  cwd     : {session.config.cwd}")
    print(f"  tools   : {session.context['tool_count']} registered")
    print(f"  skills  : {get_skill_count()} loaded")
    n = len(read_memory_index(session.memory_dir).splitlines()) if session.memory_index else 0
    print(f"  memories: {n} indexed")
    print("输入问题，回车发送。输入 q 退出。\n")

    from ui.terminal import TerminalUI
    TerminalUI(session).run()


if __name__ == "__main__":
    main()
