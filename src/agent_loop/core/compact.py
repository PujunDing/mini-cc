"""上下文压缩 —— 四层管线 + emergency + compact 工具。

执行顺序：L3 → L1 → L2 → [token 检查] → L4
原则：低成本在前，高成本在后。L1-L3 零 API 调用，L4 1 次 API 调用。
"""

import json
import time
from pathlib import Path

from anthropic import Anthropic


# ═══════════════════════════════════════════════════════════
#  工具函数
# ═══════════════════════════════════════════════════════════

def estimate_size(messages: list[dict]) -> int:
    """估算 messages 的字符串长度。"""
    return len(str(messages))


def _block_type(block) -> str | None:
    if isinstance(block, dict):
        return block.get("type")
    return getattr(block, "type", None)


def _message_has_tool_use(msg: dict) -> bool:
    if msg.get("role") != "assistant":
        return False
    content = msg.get("content")
    if not isinstance(content, list):
        return False
    return any(_block_type(b) == "tool_use" for b in content)


def _is_tool_result_message(msg: dict) -> bool:
    if msg.get("role") != "user":
        return False
    content = msg.get("content")
    if not isinstance(content, list):
        return False
    return any(
        isinstance(b, dict) and b.get("type") == "tool_result"
        for b in content
    )


def _collect_tool_results(messages: list[dict]) -> list[tuple[int, int, dict]]:
    """收集所有 tool_result block 的位置信息。(msg_index, block_index, block)"""
    blocks = []
    for mi, msg in enumerate(messages):
        if msg.get("role") != "user":
            continue
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        for bi, block in enumerate(content):
            if isinstance(block, dict) and block.get("type") == "tool_result":
                blocks.append((mi, bi, block))
    return blocks


# ═══════════════════════════════════════════════════════════
#  L1: snip_compact — 消息数 > max_messages 时剪掉中间
# ═══════════════════════════════════════════════════════════

def snip_compact(messages: list[dict], max_messages: int = 50) -> list[dict]:
    """当 messages 超过 max_messages 条时，保留头尾，中间替换为占位符。

    智能避让：不会拆散 tool_use 和紧随的 tool_result 配对。
    """
    if len(messages) <= max_messages:
        return messages

    keep_head = 3
    keep_tail = max_messages - keep_head
    head_end = keep_head
    tail_start = len(messages) - keep_tail

    # 如果 head_end-1 是带 tool_use 的 assistant 消息，把后面的
    # tool_result 消息一并保留（配对完整性）
    if head_end > 0 and _message_has_tool_use(messages[head_end - 1]):
        while head_end < len(messages) and _is_tool_result_message(messages[head_end]):
            head_end += 1

    # 如果 tail_start 是 tool_result 且前一条是带 tool_use 的 assistant，
    # 把 assistant 也保留
    if (tail_start > 0 and tail_start < len(messages)
            and _is_tool_result_message(messages[tail_start])
            and _message_has_tool_use(messages[tail_start - 1])):
        tail_start -= 1

    if head_end >= tail_start:
        return messages  # 无法安全裁剪

    snipped = tail_start - head_end
    return (
        messages[:head_end]
        + [{"role": "user", "content": f"[snipped {snipped} messages]"}]
        + messages[tail_start:]
    )


# ═══════════════════════════════════════════════════════════
#  L2: micro_compact — 旧 tool_result 替换为占位符
# ═══════════════════════════════════════════════════════════

def micro_compact(messages: list[dict], keep_recent: int = 3, cache_ttl_seconds: int = 300) -> list[dict]:
    """时间感知压缩：cache TTL 内 + 最后 keep_recent 条保留，过期的替换为占位符。

    双层保护：
      - cache_ttl_seconds 内的结果无脑保留（模型可能还在用）
      - 最后 keep_recent 条绝不舍弃（安全底线）
      - 两个条件之外且 >120 字符的才压缩
    """
    tool_results = _collect_tool_results(messages)
    if len(tool_results) <= keep_recent:
        return messages

    now = time.time()
    for _, _, block in tool_results[:-keep_recent]:
        age = now - block.get("_timestamp", 0)
        if age > cache_ttl_seconds and len(block.get("content", "")) > 120:
            block["content"] = "[Earlier tool result compacted. Re-run if needed.]"
    return messages


# ═══════════════════════════════════════════════════════════
#  L3: tool_result_budget — 大工具结果落盘
# ═══════════════════════════════════════════════════════════

def persist_large_output(
    tool_use_id: str,
    output: str,
    results_dir: Path,
    persist_threshold: int = 30000,
) -> str:
    """超过阈值的结果写入磁盘，返回持久化引用字符串。"""
    if len(output) <= persist_threshold:
        return output
    results_dir.mkdir(parents=True, exist_ok=True)
    path = results_dir / f"{tool_use_id}.txt"
    if not path.exists():
        path.write_text(output, encoding="utf-8")
    return (
        f"<persisted-output>\n"
        f"Full output: {path}\n"
        f"Preview:\n{output[:2000]}\n"
        f"</persisted-output>"
    )


def tool_result_budget(
    messages: list[dict],
    max_bytes: int = 200_000,
    persist_threshold: int = 30000,
    results_dir: Path = Path(".task_outputs/tool-results"),
) -> list[dict]:
    """若最后一轮 tool_results 总大小超预算，将最大结果落盘。"""
    if not messages:
        return messages

    last = messages[-1]
    if (last.get("role") != "user"
            or not isinstance(last.get("content"), list)):
        return messages

    blocks = [
        (i, b) for i, b in enumerate(last["content"])
        if isinstance(b, dict) and b.get("type") == "tool_result"
    ]
    total = sum(len(str(b.get("content", ""))) for _, b in blocks)
    if total <= max_bytes:
        return messages

    ranked = sorted(blocks, key=lambda p: len(str(p[1].get("content", ""))), reverse=True)
    for _, block in ranked:
        if total <= max_bytes:
            break
        content = str(block.get("content", ""))
        if len(content) <= persist_threshold:
            continue
        tid = block.get("tool_use_id", "unknown")
        block["content"] = persist_large_output(tid, content, results_dir, persist_threshold)
        total = sum(len(str(b.get("content", ""))) for _, b in blocks)

    return messages


# ═══════════════════════════════════════════════════════════
#  L4: compact_history — LLM 摘要（1 API call）
# ═══════════════════════════════════════════════════════════

def write_transcript(messages: list[dict], transcript_dir: Path) -> Path:
    """存档完整对话到 JSONL 文件。"""
    transcript_dir.mkdir(parents=True, exist_ok=True)
    path = transcript_dir / f"transcript_{int(time.time())}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for msg in messages:
            f.write(json.dumps(msg, default=str) + "\n")
    return path


def _summarize(messages: list[dict], client: Anthropic, model: str, max_tokens: int) -> str:
    """调 LLM 生成对话摘要。"""
    prompt = (
        "Summarize this coding-agent conversation so work can continue.\n"
        "Preserve: 1. current goal, 2. key findings/decisions, 3. files read/changed, "
        "4. remaining work, 5. user constraints.\n"
        "Be compact but concrete.\n\n"
        + str(messages)[:80000]
    )
    response = client.messages.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=2000,
    )
    parts = []
    for block in response.content:
        if getattr(block, "type", None) == "text":
            parts.append(getattr(block, "text", ""))
    return "\n".join(parts).strip() or "(empty summary)"


def compact_history(
    messages: list[dict],
    client: Anthropic,
    model: str,
    transcript_dir: Path,
    max_tokens: int = 2000,
) -> list[dict]:
    """存档 + LLM 摘要 → 替换全部 messages 为单条 compact 消息。"""
    tpath = write_transcript(messages, transcript_dir)
    print(f"[transcript saved: {tpath}]")
    summary = _summarize(messages, client, model, max_tokens)
    return [{"role": "user", "content": f"[Compacted]\n\n{summary}"}]


def _sanitize_pairs(messages: list[dict]) -> list[dict]:
    """确保每条 assistant(tool_use) 后紧跟对应的 user(tool_result)。

    压缩管线可能在不安全的位置截断消息——如果 assistant 消息含 tool_use 但后一条
    消息不含对应 tool_result，API 会报 400 错误。此函数扫描并移除非法的尾部消息。
    """
    i = 0
    while i < len(messages):
        msg = messages[i]
        if msg.get("role") == "assistant":
            content = msg.get("content")
            if isinstance(content, list):
                has_tool_use = any(
                    (isinstance(b, dict) and b.get("type") == "tool_use")
                    or (hasattr(b, "type") and b.type == "tool_use")
                    for b in content
                )
                if has_tool_use:
                    # 下一条消息必须存在且包含 tool_result
                    if i + 1 >= len(messages):
                        return messages[:i]
                    next_msg = messages[i + 1]
                    next_content = next_msg.get("content")
                    if isinstance(next_content, list):
                        has_result = any(
                            (isinstance(b, dict) and b.get("type") == "tool_result")
                            or (hasattr(b, "type") and b.type == "tool_result")
                            for b in next_content
                        )
                        if not has_result:
                            return messages[:i]
                    else:
                        # 后一条消息的 content 不是 list（是普通文本）→ 不是 tool_result → 孤儿
                        return messages[:i]
        i += 1
    return messages


def reactive_compact(
    messages: list[dict],
    client: Anthropic,
    model: str,
    transcript_dir: Path,
    max_tokens: int = 2000,
) -> list[dict]:
    """Emergency：API 报 prompt_too_long 时，存档 + 摘要前部 + 保留最近 5 条。"""
    tpath = write_transcript(messages, transcript_dir)
    print(f"[reactive compact — transcript saved: {tpath}]")
    tail_start = max(0, len(messages) - 5)

    # 向后扩展 tail，直到切割点不会拆散 tool_use ↔ tool_result 配对
    for _ in range(10):  # 最多退 10 步，防止无限循环
        if tail_start <= 0:
            break
        # 如果 tail 第一个消息是 tool_result，连带它前面的 tool_use 一起保留
        if _is_tool_result_message(messages[tail_start]):
            if tail_start > 0 and _message_has_tool_use(messages[tail_start - 1]):
                tail_start -= 1
                continue
        # 如果 tail 第一个消息是 tool_use，它后面有 tool_result 但前面的
        # summary 是 user role，API 不会报错——但如果 tool_result 被切除
        # 就会报错。保守起见：把 tool_use 也带进 tail
        # （tool_use 后面必定紧跟 tool_result，否则原始对话就已非法）
        break

    summary = _summarize(messages[:tail_start], client, model, max_tokens)
    return [{"role": "user", "content": f"[Reactive compact]\n\n{summary}"}] + messages[tail_start:]
