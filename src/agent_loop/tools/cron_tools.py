"""Cron 调度工具 —— schedule / list / cancel。"""

from agent_loop.core import cron
from agent_loop.tools.base import Tool


class ScheduleCronTool(Tool):
    name = "schedule_cron"
    description = (
        "Schedule a recurring or one-shot cron job. "
        "cron is 5-field: minute hour day-of-month month day-of-week (e.g. '*/5 * * * *')."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "cron": {"type": "string", "description": "5-field cron expression."},
            "prompt": {"type": "string", "description": "Message to inject when fired."},
            "recurring": {"type": "boolean", "description": "True=repeat, False=one-shot."},
            "durable": {"type": "boolean", "description": "True=persist to disk."},
        },
        "required": ["cron", "prompt"],
    }

    def execute(self, cron_expr: str = "", prompt: str = "",
                recurring: bool = True, durable: bool = True, **kwargs) -> str:
        # 兼容参数名
        expr = cron_expr or kwargs.get("cron", "")
        msg = prompt or kwargs.get("prompt", "")
        result = cron.schedule_job(expr, msg, recurring, durable)
        if isinstance(result, str):
            return f"Error: {result}"
        return f"Scheduled {result.id}: '{result.cron}' {result.prompt}"


class ListCronsTool(Tool):
    name = "list_crons"
    description = "List all registered cron jobs."
    input_schema = {"type": "object", "properties": {}, "required": []}

    def execute(self, **kwargs) -> str:
        jobs = cron.list_jobs()
        if not jobs:
            return "No cron jobs."
        lines = []
        for j in jobs:
            tag = "recurring" if j.recurring else "one-shot"
            dur = "durable" if j.durable else "session"
            lines.append(f"  {j.id}: '{j.cron}' {j.prompt[:50]} [{tag}, {dur}]")
        return "\n".join(lines)


class CancelCronTool(Tool):
    name = "cancel_cron"
    description = "Cancel a cron job by ID."
    input_schema = {
        "type": "object",
        "properties": {"job_id": {"type": "string"}},
        "required": ["job_id"],
    }

    def execute(self, job_id: str = "", **kwargs) -> str:
        jid = job_id or kwargs.get("job_id", "")
        return cron.cancel_job(jid)
