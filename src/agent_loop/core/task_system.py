"""任务管理系统 —— 结构化任务 + JSON 持久化 + 依赖编排。

存储: workspace/.tasks/task_{id}.json

生命周期: pending → in_progress → completed
  - create_task: 新建任务，可指定 blockedBy 依赖
  - claim_task: 认领 pending 任务（依赖全部完成才能认领）
  - complete_task: 完成 in_progress 任务，自动报告解锁的下游任务
"""

import json
import random
import time
from dataclasses import dataclass, asdict
from pathlib import Path


@dataclass
class Task:
    id: str
    subject: str
    description: str
    status: str          # pending | in_progress | completed
    owner: str | None
    blockedBy: list[str]
    worktree: str | None = None   # s18: 绑定的 worktree 名称


def _task_path(tasks_dir: Path, task_id: str) -> Path:
    return tasks_dir / f"{task_id}.json"


def create_task(subject: str, tasks_dir: Path,
                description: str = "",
                blockedBy: list[str] | None = None) -> Task:
    task = Task(
        id=f"task_{int(time.time())}_{random.randint(0, 9999):04d}",
        subject=subject,
        description=description,
        status="pending",
        owner=None,
        blockedBy=blockedBy or [],
    )
    save_task(task, tasks_dir)
    return task


def save_task(task: Task, tasks_dir: Path) -> None:
    _task_path(tasks_dir, task.id).write_text(
        json.dumps(asdict(task), indent=2), encoding="utf-8")


def load_task(task_id: str, tasks_dir: Path) -> Task:
    return Task(**json.loads(_task_path(tasks_dir, task_id).read_text(encoding="utf-8")))


def list_tasks(tasks_dir: Path) -> list[Task]:
    paths = sorted(tasks_dir.glob("task_*.json"))
    return [Task(**json.loads(p.read_text(encoding="utf-8"))) for p in paths]


def can_start(task_id: str, tasks_dir: Path) -> bool:
    """所有 blockedBy 任务都已 completed 才能启动。"""
    task = load_task(task_id, tasks_dir)
    for dep_id in task.blockedBy:
        dep_path = _task_path(tasks_dir, dep_id)
        if not dep_path.exists():
            return False
        if load_task(dep_id, tasks_dir).status != "completed":
            return False
    return True


def claim_task(task_id: str, tasks_dir: Path, owner: str = "agent") -> str:
    task = load_task(task_id, tasks_dir)
    if task.status != "pending":
        return f"Task {task_id} is {task.status}, cannot claim."
    if task.owner:
        return f"Task {task_id} already owned by {task.owner}."
    if not can_start(task_id, tasks_dir):
        deps = [d for d in task.blockedBy
                if not _task_path(tasks_dir, d).exists()
                or load_task(d, tasks_dir).status != "completed"]
        return f"Blocked by: {deps}"
    task.owner = owner
    task.status = "in_progress"
    save_task(task, tasks_dir)
    print(f"  \033[36m[claim] {task.subject} in_progress\033[0m")
    return f"Claimed {task.id} ({task.subject})"


def complete_task(task_id: str, tasks_dir: Path) -> str:
    task = load_task(task_id, tasks_dir)
    if task.status != "in_progress":
        return f"Task {task_id} is {task.status}, cannot complete."
    task.status = "completed"
    save_task(task, tasks_dir)
    # 检查下游解锁
    unblocked = []
    for t in list_tasks(tasks_dir):
        if t.status == "pending" and t.blockedBy and can_start(t.id, tasks_dir):
            unblocked.append(t.subject)
    print(f"  \033[32m[complete] {task.subject} [done]\033[0m")
    msg = f"Completed {task.id} ({task.subject})"
    if unblocked:
        msg += f"\nUnblocked: {', '.join(unblocked)}"
        print(f"  \033[33m[unblocked] {', '.join(unblocked)}\033[0m")
    return msg


def bind_task_to_worktree(task_id: str, tasks_dir: Path, worktree_name: str) -> str:
    """将任务绑定到 worktree（不改变 status）。"""
    task = load_task(task_id, tasks_dir)
    task.worktree = worktree_name
    save_task(task, tasks_dir)
    print(f"  \033[33m[bind] {task.subject} -> worktree:{worktree_name}\033[0m")
    return f"Bound {task.id} to worktree '{worktree_name}'"
