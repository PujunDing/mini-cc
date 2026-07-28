"""Flask SSE 后端 —— 终端输出转 SSE 事件流。

启动:  python -m ui.web.server  (from src/)
"""

import json
import os
import queue
import sys
import threading
import time

_src = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _src not in sys.path:
    sys.path.insert(0, _src)

from flask import Flask, Response, render_template, request, stream_with_context

from agent_loop.core.agent_setup import setup_agent
from agent_loop.core.loop import agent_loop
from agent_loop.core.output_util import capture_print, extract_last_assistant_text
from agent_loop.tools.team_tools import consume_lead_inbox
from agent_loop.core import cron as cron_module

app = Flask(__name__, template_folder="templates", static_folder="static")
_session = None
_lock = threading.Lock()
_agent_busy = False
_wake_events: list[str] = []
_history: list[dict] = []


def _get_session():
    global _session
    if _session is None:
        _session = setup_agent()
    return _session


def _start_wake_poller():
    """后台：检 inbox/bg/cron，事件存入 _wake_events 供请求时消费。"""
    def _poll():
        s = _get_session()
        while True:
            time.sleep(1)
            parts = []
            inbox = consume_lead_inbox(s.bus, route_protocol=True)
            if inbox:
                lines = [f"From {m['from']}: {m['content'][:200]}" for m in inbox]
                parts.append("[Inbox]\n" + "\n".join(lines))
            bg = s.bg_runner.collect()
            parts.extend(bg)
            cron_jobs = cron_module.consume_cron_queue()
            for job in cron_jobs:
                parts.append(f"[Scheduled] {job.prompt}")
            if parts:
                with _lock:
                    _wake_events.append("\n".join(parts))
    threading.Thread(target=_poll, daemon=True).start()


def _drain_wake_events() -> list[str]:
    """消费所有待处理的 wake 事件。"""
    with _lock:
        evts = list(_wake_events)
        _wake_events.clear()
    return evts


def _run_agent(sse_queue: queue.Queue):
    global _agent_busy
    if _agent_busy:
        sse_queue.put(json.dumps({"type": "done"}))
        return
    _agent_busy = True

    def _emit(text: str, end: str = "\n"):
        sse_queue.put(json.dumps({"type": "output", "text": text + end}))

    s = _get_session()
    try:
        with capture_print(_emit):
            agent_loop(
                client=s.client, model=s.config.model,
                context=s.context, messages=_history,
                registry=s.registry,
                max_tokens=s.config.max_tokens,
                transcript_dir=s.transcript_dir,
                results_dir=s.results_dir,
                memory_dir=s.memory_dir,
                background_runner=s.bg_runner,
                recovery=s.config.recovery,
            )
    finally:
        _agent_busy = False

    txt = extract_last_assistant_text(_history)
    if txt:
        sse_queue.put(json.dumps({"type": "output", "text": txt + "\n"}))
    sse_queue.put(json.dumps({"type": "done"}))


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json()
    query = data.get("query", "").strip()
    if not query:
        return {"error": "empty query"}, 400

    # 注入待处理的 wake 事件到共享 history
    with _lock:
        wake_content = "\n".join(_drain_wake_events())
        if wake_content:
            _history.append({"role": "user", "content": wake_content})
        _history.append({"role": "user", "content": query})
    sse_queue: queue.Queue = queue.Queue()
    threading.Thread(target=_run_agent, args=(sse_queue,), daemon=True).start()

    def generate():
        while True:
            try:
                msg = sse_queue.get(timeout=0.2)
                data_obj = json.loads(msg)
                yield f"data: {msg}\n\n"
                if data_obj.get("type") == "done":
                    break
            except queue.Empty:
                continue

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.route("/api/btw", methods=["POST"])
def api_btw():
    data = request.get_json()
    query = data.get("query", "").strip()
    if not query:
        return {"error": "empty"}, 400

    def generate():
        ctx = [{"role": "user", "content": query}]
        s = _get_session()
        try:
            with s.client.messages.stream(
                model=s.config.model,
                system="Answer concisely. No tools.",
                messages=ctx, max_tokens=400,
            ) as stream:
                for text in stream.text_stream:
                    yield f"data: {json.dumps({'type': 'output', 'text': text})}\n\n"
                stream.get_final_message()
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'text': str(e)})}\n\n"
        yield "data: {\"type\": \"done\"}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


_start_wake_poller()

if __name__ == "__main__":
    s = _get_session()
    print(f"mini-cc web UI: http://localhost:8765")
    print(f"  model: {s.config.model}")
    print(f"  tools: {s.context['tool_count']} registered")
    app.run(host="0.0.0.0", port=8765, debug=False, threaded=True)
