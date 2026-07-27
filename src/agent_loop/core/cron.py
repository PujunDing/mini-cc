"""Cron 调度器 —— 定时任务 + 持久化 + 自动触发。

四层架构:
  1. Scheduler (daemon 线程): 每 1s 检查 cron 表达式 → 匹配则入队
  2. Queue (线程安全 list): 解耦调度与消费
  3. Queue Processor (daemon 线程): agent 空闲时自动触发
  4. Consumer (agent_loop): 每轮顶部消费队列，注入消息

持久化: .scheduled_tasks.json (durable=True 的任务重启恢复)
"""

import json
import random
import threading
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path


@dataclass
class CronJob:
    id: str           # "cron_001234"
    cron: str         # "*/5 * * * *"
    prompt: str       # 触发时注入的消息
    recurring: bool   # True=重复, False=一次性
    durable: bool     # True=落盘


# 全局状态
scheduled_jobs: dict[str, CronJob] = {}
cron_queue: list[CronJob] = []
cron_lock = threading.Lock()
_last_fired: dict[str, str] = {}  # job_id → "YYYY-MM-DD HH:MM"
_durable_path: Path | None = None


# ═══════════════════════════════════════════════════════════
#  Cron 表达式匹配
# ═══════════════════════════════════════════════════════════

def _field_matches(field: str, value: int) -> bool:
    """单个 cron 字段匹配。"""
    if field == "*":
        return True
    if field.startswith("*/"):
        step = int(field[2:])
        return step > 0 and value % step == 0
    if "," in field:
        return any(_field_matches(f.strip(), value) for f in field.split(","))
    if "-" in field:
        lo, hi = field.split("-", 1)
        return int(lo) <= value <= int(hi)
    return value == int(field)


def cron_matches(cron_expr: str, dt: datetime) -> bool:
    """5 字段 cron 表达式匹配。DOM 和 DOW 均为非 * 时取 OR。"""
    fields = cron_expr.strip().split()
    if len(fields) != 5:
        return False
    minute, hour, dom, month, dow = fields
    dow_val = (dt.weekday() + 1) % 7  # Python Mon=0 → cron Sun=0

    if not (_field_matches(minute, dt.minute)
            and _field_matches(hour, dt.hour)
            and _field_matches(month, dt.month)):
        return False
    dom_ok = _field_matches(dom, dt.day)
    dow_ok = _field_matches(dow, dow_val)
    if dom == "*" and dow == "*":
        return True
    if dom == "*":
        return dow_ok
    if dow == "*":
        return dom_ok
    return dom_ok or dow_ok


# ═══════════════════════════════════════════════════════════
#  验证
# ═══════════════════════════════════════════════════════════

def _validate_field(field: str, lo: int, hi: int) -> str | None:
    if field == "*":
        return None
    if field.startswith("*/"):
        s = field[2:]
        if not s.isdigit() or int(s) <= 0:
            return f"Invalid step: {field}"
        return None
    if "," in field:
        for p in field.split(","):
            err = _validate_field(p.strip(), lo, hi)
            if err:
                return err
        return None
    if "-" in field:
        a, b = field.split("-", 1)
        if not a.isdigit() or not b.isdigit():
            return f"Invalid range: {field}"
        if int(a) < lo or int(a) > hi or int(b) < lo or int(b) > hi:
            return f"Range {field} out of bounds [{lo}-{hi}]"
        return None
    if not field.isdigit():
        return f"Invalid field: {field}"
    if int(field) < lo or int(field) > hi:
        return f"Value {field} out of bounds [{lo}-{hi}]"
    return None


def validate_cron(cron_expr: str) -> str | None:
    fields = cron_expr.strip().split()
    if len(fields) != 5:
        return f"Expected 5 fields, got {len(fields)}"
    bounds = [(0, 59), (0, 23), (1, 31), (1, 12), (0, 6)]
    names = ["minute", "hour", "day-of-month", "month", "day-of-week"]
    for i, (f, (lo, hi), n) in enumerate(zip(fields, bounds, names)):
        err = _validate_field(f, lo, hi)
        if err:
            return f"{n}: {err}"
    return None


# ═══════════════════════════════════════════════════════════
#  持久化
# ═══════════════════════════════════════════════════════════

def save_durable_jobs():
    if not _durable_path:
        return
    durable = [asdict(j) for j in scheduled_jobs.values() if j.durable]
    _durable_path.write_text(json.dumps(durable, indent=2), encoding="utf-8")


def load_durable_jobs(path: Path):
    global _durable_path
    _durable_path = path
    if not path.exists():
        return
    try:
        jobs_data = json.loads(path.read_text(encoding="utf-8"))
        valid_count = 0
        for j in jobs_data:
            job = CronJob(**j)
            err = validate_cron(job.cron)
            if err:
                print(f"  \033[31m[cron] skipping invalid {job.id}: {err}\033[0m")
                continue
            scheduled_jobs[job.id] = job
            valid_count += 1
        if valid_count:
            print(f"  \033[35m[cron] loaded {valid_count} durable job(s)\033[0m")
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════
#  调度 & 队列
# ═══════════════════════════════════════════════════════════

def schedule_job(cron: str, prompt: str, recurring: bool = True,
                 durable: bool = True) -> CronJob | str:
    err = validate_cron(cron)
    if err:
        return err
    job = CronJob(
        id=f"cron_{random.randint(0, 999999):06d}",
        cron=cron, prompt=prompt,
        recurring=recurring, durable=durable,
    )
    with cron_lock:
        scheduled_jobs[job.id] = job
    if durable:
        save_durable_jobs()
    print(f"  \033[35m[cron register] {job.id} '{cron}' {prompt[:40]}\033[0m")
    return job


def cancel_job(job_id: str) -> str:
    with cron_lock:
        job = scheduled_jobs.pop(job_id, None)
    if not job:
        return f"Job {job_id} not found"
    if job.durable:
        save_durable_jobs()
    print(f"  \033[31m[cron cancel] {job_id}\033[0m")
    return f"Cancelled {job_id}"


def list_jobs() -> list[CronJob]:
    with cron_lock:
        return list(scheduled_jobs.values())


def consume_cron_queue() -> list[CronJob]:
    with cron_lock:
        fired = list(cron_queue)
        cron_queue.clear()
    return fired


def has_cron_queue() -> bool:
    with cron_lock:
        return bool(cron_queue)


# ═══════════════════════════════════════════════════════════
#  Scheduler 线程
# ═══════════════════════════════════════════════════════════

def cron_scheduler_loop():
    while True:
        time.sleep(1)
        now = datetime.now()
        marker = now.strftime("%Y-%m-%d %H:%M")
        with cron_lock:
            for job in list(scheduled_jobs.values()):
                try:
                    if cron_matches(job.cron, now):
                        if _last_fired.get(job.id) != marker:
                            cron_queue.append(job)
                            _last_fired[job.id] = marker
                            print(f"  \033[35m[cron fire] {job.id}: {job.prompt[:40]}\033[0m")
                        if not job.recurring:
                            scheduled_jobs.pop(job.id, None)
                            if job.durable:
                                save_durable_jobs()
                except Exception as e:
                    print(f"  \033[31m[cron error] {job.id}: {e}\033[0m")


def start_scheduler():
    t = threading.Thread(target=cron_scheduler_loop, daemon=True)
    t.start()
    print("  \033[35m[cron] scheduler started\033[0m")


# ═══════════════════════════════════════════════════════════
#  Queue Processor 线程（agent 空闲时自动处理 cron）
# ═══════════════════════════════════════════════════════════

_agent_lock = threading.Lock()
_agent_loop_fn = None
_agent_messages = None


def _get_agent_lock():
    return _agent_lock


def set_agent_context(loop_fn, messages_ref: list):
    global _agent_loop_fn, _agent_messages
    _agent_loop_fn = loop_fn
    _agent_messages = messages_ref


def queue_processor_loop():
    while True:
        time.sleep(0.2)
        if not has_cron_queue():
            continue
        if not _agent_lock.acquire(blocking=False):
            continue
        try:
            if not has_cron_queue():
                continue
            print("\n  \033[35m[queue processor] delivering scheduled work\033[0m")
            if _agent_loop_fn and _agent_messages is not None:
                _agent_loop_fn()
        finally:
            _agent_lock.release()


def start_queue_processor():
    t = threading.Thread(target=queue_processor_loop, daemon=True)
    t.start()
    print("  \033[35m[cron] queue processor started\033[0m")
