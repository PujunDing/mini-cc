"""Worktree 隔离 —— git worktree + 目录沙箱 + 任务绑定 + 生命周期日志。

若 workspace 不是 git repo，提示先 git init。
每个 worktree 在 .worktrees/{name}/ 下，分支 wt/{name}。
Teammate claim 任务时自动切 cwd 到对应 worktree。
"""

import json
import re
import subprocess
import time
from pathlib import Path

VALID_WT_NAME = re.compile(r'^[A-Za-z0-9._-]{1,64}$')


def validate_worktree_name(name: str) -> str | None:
    if not name:
        return "Worktree name cannot be empty"
    if name in (".", ".."):
        return f"'{name}' is not a valid worktree name"
    if not VALID_WT_NAME.match(name):
        return (f"Invalid worktree name '{name}': "
                "only letters, digits, dots, underscores, dashes (1-64 chars)")
    return None


def _git(args: list[str], cwd: Path) -> tuple[bool, str]:
    try:
        r = subprocess.run(["git"] + args, cwd=cwd,
                           capture_output=True, text=True, timeout=30)
        out = (r.stdout + r.stderr).strip()
        return r.returncode == 0, out[:5000] if out else "(no output)"
    except subprocess.TimeoutExpired:
        return False, "Error: git timeout"


def _log_event(worktrees_dir: Path, event_type: str, name: str, task_id: str = ""):
    events_file = worktrees_dir / "events.jsonl"
    event = {"type": event_type, "worktree": name,
             "task_id": task_id, "ts": time.time()}
    with open(events_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def create_worktree(name: str, repo_root: Path,
                    worktrees_dir: Path,
                    task_id: str = "",
                    bind_fn=None) -> str:
    """git worktree add + 分支 + 任务绑定。"""
    err = validate_worktree_name(name)
    if err:
        return f"Error: {err}"
    if not (repo_root / ".git").exists():
        return "Error: not a git repo. Run 'git init' first."
    path = worktrees_dir / name
    if path.exists():
        return f"Worktree '{name}' already exists at {path}"
    ok, out = _git(["worktree", "add", str(path), "-b", f"wt/{name}", "HEAD"],
                   repo_root)
    if not ok:
        return f"Git error: {out}"
    if task_id and bind_fn:
        bind_fn(task_id, name)
    _log_event(worktrees_dir, "create", name, task_id)
    print(f"  \033[33m[worktree] created: {name} at {path}\033[0m")
    return f"Worktree '{name}' created at {path}"


def _count_changes(path: Path) -> tuple[int, int]:
    """统计 worktree 中的未提交文件和未 push 的 commit。"""
    try:
        r1 = subprocess.run(["git", "status", "--porcelain"], cwd=path,
                            capture_output=True, text=True, timeout=10)
        files = len([l for l in r1.stdout.strip().splitlines() if l.strip()])
        r2 = subprocess.run(["git", "log", "@{push}..HEAD", "--oneline"],
                            cwd=path, capture_output=True, text=True, timeout=10)
        commits = len([l for l in r2.stdout.strip().splitlines() if l.strip()])
        return files, commits
    except Exception:
        return -1, -1


def remove_worktree(name: str, repo_root: Path,
                    worktrees_dir: Path,
                    discard_changes: bool = False) -> str:
    """删除 worktree。默认拒绝有未提交改动。"""
    err = validate_worktree_name(name)
    if err:
        return f"Error: {err}"
    path = worktrees_dir / name
    if not path.exists():
        return f"Worktree '{name}' not found"
    if not discard_changes:
        files, commits = _count_changes(path)
        if files < 0:
            return (f"Cannot verify worktree '{name}' status. "
                    "Use discard_changes=true to force removal.")
        if files > 0 or commits > 0:
            return (f"Worktree '{name}' has {files} uncommitted file(s) "
                    f"and {commits} unpushed commit(s). "
                    "Use discard_changes=true to force removal, "
                    "or keep_worktree to preserve for review.")
    ok1, _ = _git(["worktree", "remove", str(path), "--force"], repo_root)
    if not ok1:
        return f"Failed to remove worktree directory for '{name}'"
    _git(["branch", "-D", f"wt/{name}"], repo_root)
    _log_event(worktrees_dir, "remove", name)
    print(f"  \033[33m[worktree] removed: {name}\033[0m")
    return f"Worktree '{name}' removed"


def keep_worktree(name: str, worktrees_dir: Path) -> str:
    """保留 worktree 供审查。"""
    err = validate_worktree_name(name)
    if err:
        return f"Error: {err}"
    _log_event(worktrees_dir, "keep", name)
    print(f"  \033[36m[worktree] kept: {name}\033[0m")
    return f"Worktree '{name}' kept for review (branch: wt/{name})"


def get_worktree_path(name: str, worktrees_dir: Path) -> Path | None:
    path = worktrees_dir / name
    return path if path.exists() else None
