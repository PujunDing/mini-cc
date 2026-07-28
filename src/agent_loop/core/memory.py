"""记忆系统 —— 跨会话持久知识，文件即记忆，无向量库。

存储: workspace/.memory/
  MEMORY.md              ← 索引（一行一条）
  {slug}.md              ← 单个记忆（YAML frontmatter + Markdown）

五层运作:
  L1: MEMORY.md 索引注入 system prompt（零 API 调用）
  L2: LLM 筛选相关记忆（1 次小 API 调用）
  L3: 记忆注入 user message（透明，模型无感）
  L4: 对话结束后提取新记忆（1 次 API 调用，用压缩前快照）
  L5: 记忆合并去重（阈值触发，1 次 API 调用）
"""

import json
import re
from pathlib import Path

from anthropic import Anthropic

MEMORY_TYPES = ["user", "feedback", "project", "reference"]


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    """解析 YAML frontmatter。"""
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    meta = {}
    for line in parts[1].strip().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, parts[2].strip()


# ═══════════════════════════════════════════════════════════
#  写入 & 索引
# ═══════════════════════════════════════════════════════════

def write_memory_file(name: str, mem_type: str, description: str, body: str,
                      memory_dir: Path, metadata: dict | None = None) -> Path:
    """写入单个记忆文件，自动重建索引。

    文件格式为 YAML frontmatter + Markdown body，与 Claude Code 兼容。
    metadata 可包含: why (str), how_to_apply (str), related (list[str]).
    """
    slug = name.lower().replace(" ", "-").replace("/", "-")
    filepath = memory_dir / f"{slug}.md"

    meta = metadata or {}
    # 将 rich body 拆分为 frontmatter 元数据 + 纯 body
    frontmatter = f"---\nname: {name}\ndescription: {description}\ntype: {mem_type}\n"
    if meta.get("why"):
        frontmatter += f"why: {meta['why']}\n"
    if meta.get("how_to_apply"):
        frontmatter += f"how_to_apply: {meta['how_to_apply']}\n"
    if meta.get("related"):
        frontmatter += f"related: [{', '.join(meta['related'])}]\n"
    frontmatter += "---\n"
    filepath.write_text(f"{frontmatter}\n{body}\n", encoding="utf-8")
    rebuild_index(memory_dir)
    return filepath


def rebuild_index(memory_dir: Path) -> None:
    """扫描所有 .md 重建 MEMORY.md 索引。"""
    lines = []
    for f in sorted(memory_dir.glob("*.md")):
        if f.name == "MEMORY.md":
            continue
        raw = f.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw)
        name = meta.get("name", f.stem)
        desc = meta.get("description", body.split("\n")[0][:80])
        lines.append(f"- [{name}]({f.name}) — {desc}")
    (memory_dir / "MEMORY.md").write_text(
        "\n".join(lines) + "\n" if lines else "",
        encoding="utf-8",
    )


# ═══════════════════════════════════════════════════════════
#  L1: 读取索引（注入 system prompt）
# ═══════════════════════════════════════════════════════════

def read_memory_index(memory_dir: Path) -> str:
    """读取 MEMORY.md，供 system prompt 注入。"""
    index_file = memory_dir / "MEMORY.md"
    if not index_file.exists():
        return ""
    return index_file.read_text(encoding="utf-8").strip()


# ═══════════════════════════════════════════════════════════
#  L2 + L3: 筛选 & 加载
# ═══════════════════════════════════════════════════════════

def _list_memory_files(memory_dir: Path) -> list[dict]:
    """列出所有记忆文件的元数据。"""
    result = []
    for f in sorted(memory_dir.glob("*.md")):
        if f.name == "MEMORY.md":
            continue
        raw = f.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw)
        result.append({
            "filename": f.name,
            "name": meta.get("name", f.stem),
            "description": meta.get("description", ""),
            "type": meta.get("type", "user"),
            "body": body,
        })
    return result


def _extract_text(content) -> str:
    """从 Anthropic content blocks 提取纯文本。"""
    if not isinstance(content, list):
        return str(content)
    parts = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            parts.append(block.get("text", ""))
        elif hasattr(block, "type") and getattr(block, "type", None) == "text":
            parts.append(getattr(block, "text", ""))
    return "\n".join(parts)


def select_relevant_memories(messages: list[dict], memory_dir: Path,
                             client: Anthropic, model: str,
                             max_items: int = 5) -> list[str]:
    """LLM 筛选与最近对话相关的记忆，失败回落关键词匹配。"""
    files = _list_memory_files(memory_dir)
    if not files:
        return []

    # 取最近 3 条 user message
    recent_texts = []
    for msg in reversed(messages):
        if msg.get("role") == "user":
            content = msg.get("content", "")
            if isinstance(content, list):
                content = _extract_text(content)
            if isinstance(content, str):
                recent_texts.append(content)
            if len(recent_texts) >= 3:
                break
    recent = " ".join(reversed(recent_texts))[:2000]
    if not recent.strip():
        return []

    # 编目
    catalog_lines = [f"{i}: {f['name']} — {f['description']}" for i, f in enumerate(files)]
    catalog = "\n".join(catalog_lines)

    prompt = (
        "Given the recent conversation and the memory catalog below, "
        "select the indices of memories that are clearly relevant. "
        "Return ONLY a JSON array of integers, e.g. [0, 3]. "
        "If none are relevant, return [].\n\n"
        f"Recent conversation:\n{recent}\n\n"
        f"Memory catalog:\n{catalog}"
    )

    try:
        response = client.messages.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200,
        )
        text = _extract_text(response.content).strip()
        match = re.search(r"\[.*?\]", text, re.DOTALL)
        if match:
            indices = json.loads(match.group())
            selected = []
            for idx in indices:
                if isinstance(idx, int) and 0 <= idx < len(files):
                    selected.append(files[idx]["filename"])
                    if len(selected) >= max_items:
                        break
            return selected
    except Exception:
        pass

    # Fallback: 关键词匹配
    keywords = [w.lower() for w in recent.split() if len(w) > 3]
    selected = []
    for f in files:
        text = (f["name"] + " " + f["description"]).lower()
        if any(kw in text for kw in keywords):
            selected.append(f["filename"])
            if len(selected) >= max_items:
                break
    return selected


def load_memories(messages: list[dict], memory_dir: Path,
                  client: Anthropic, model: str) -> str:
    """加载相关记忆内容，返回 XML 块。"""
    selected = select_relevant_memories(messages, memory_dir, client, model)
    if not selected:
        return ""

    parts = ["<relevant_memories>"]
    for filename in selected:
        content = (memory_dir / filename).read_text(encoding="utf-8")
        parts.append(content)
    parts.append("</relevant_memories>")
    return "\n\n".join(parts)


# ═══════════════════════════════════════════════════════════
#  L4: 提取新记忆
# ═══════════════════════════════════════════════════════════

def extract_memories(messages: list[dict], memory_dir: Path,
                     client: Anthropic, model: str) -> None:
    """从最近 10 条对话中提取新记忆。"""
    dialogue_parts = []
    for msg in messages[-10:]:
        role = msg.get("role", "?")
        content = msg.get("content", "")
        if isinstance(content, list):
            content = _extract_text(content)
        if isinstance(content, str) and content.strip():
            dialogue_parts.append(f"{role}: {content}")
    dialogue = "\n".join(dialogue_parts)
    if not dialogue.strip():
        return

    existing = _list_memory_files(memory_dir)
    existing_desc = (
        "\n".join(f"- {m['name']}: {m['description']}" for m in existing)
        if existing else "(none)"
    )

    prompt = (
        "Extract durable knowledge from this coding dialogue that will help "
        "future sessions. Return a JSON array of new memory objects. "
        "Each item: {name, type, description, body}. "
        "Omit anything already covered by existing memories.\n\n"
        "Memory types and examples:\n\n"
        "1. user — preferences, coding style, tool/language choices\n"
        "   Example: {name:'prefers-fstrings', type:'user', "
        "description:'Prefers f-strings', "
        "body:'User prefers f-strings over .format() for string formatting.'}\n\n"
        "2. feedback — corrections or guidance the user gave.\n"
        "   Body MUST include **Why:** and **How to apply:**.\n"
        "   Example: {name:'use-parameterized-sql', type:'feedback', "
        "description:'Always use parameterized queries', "
        "body:'User corrected: use parameterized SQL queries. "
        "**Why:** prevents injection. **How to apply:** never f-string user input into SQL.'}\n\n"
        "3. project — non-obvious project facts NOT derivable from code/git: "
        "constraints, architecture decisions, ongoing goals, gotchas, limitations.\n"
        "   Include decisions (why X over Y), gotchas (OS-specific issues, API quirks), "
        "constraints (pinned versions, deployment limits).\n"
        "   Example: {name:'sun-api-english-only', type:'project', "
        "description:'sunrise-sunset API returns English names', "
        "body:'wttr.in geocoding returns English city names only. "
        "Chinese city queries may fail. **How to apply:** use English city names.'}\n"
        "   Example: {name:'chose-sqlite-over-postgres', type:'project', "
        "description:'Selected SQLite for weather-cli', "
        "body:'Chose SQLite instead of PostgreSQL. "
        "**Why:** single-user CLI, no concurrent writes needed. "
        "**How to apply:** don't suggest Postgres migration.'}\n"
        "   Example: {name:'win-cmd-no-and-and', type:'project', "
        "description:'cmd.exe does not support &&', "
        "body:'On Windows, cmd.exe does not support && for chaining commands. "
        "Use & instead. **How to apply:** always check OS before chaining commands.'}\n\n"
        "4. reference — external URLs, docs, ticket numbers, API references\n"
        "   Example: {name:'wttr-api-docs', type:'reference', "
        "description:'wttr.in API docs', "
        "body:'wttr.in API: https://github.com/chubin/wttr.in. "
        "Related: [[sun-api-english-only]]'}\n\n"
        "Rules:\n"
        "- name: kebab-case slug\n"
        "- description: one line for index lookup\n"
        "- body: markdown. Link related memories with [[name]]. "
        "A [[name]] that doesn't exist yet is fine — it marks future work.\n"
        "- Extract IMPLICIT preferences too — coding patterns the user consistently "
        "chooses without saying 'I prefer', errors they encounter and fix, "
        "tools/libraries they gravitate toward, constraints they work around.\n"
        "- Only skip facts already in the existing memories list below.\n"
        "- If nothing new, return []. Err on the side of extraction.\n\n"
        f"Existing memories:\n{existing_desc}\n\n"
        f"Dialogue (last {min(len(messages), 10)} turns):\n{dialogue[:4000]}"
    )

    try:
        response = client.messages.create(
            model=model, messages=[{"role": "user", "content": prompt}], max_tokens=800)
        text = _extract_text(response.content).strip()
        match = re.search(r"\[.*\]", text, re.DOTALL)
        if not match:
            return
        items = json.loads(match.group())
        if not items:
            return
        count = 0
        for mem in items:
            name = mem.get("name", f"memory-{len(existing)}")
            mem_type = mem.get("type", "user")
            desc = mem.get("description", "")
            body = mem.get("body", "")
            if desc and body:
                write_memory_file(name, mem_type, desc, body, memory_dir)
                count += 1
        if count:
            print(f"\033[33m[Memory: extracted {count} new memories]\033[0m")
    except Exception as e:
        print(f"\033[90m[Memory: extraction failed — {type(e).__name__}: {str(e)[:80]}]\033[0m")


# ═══════════════════════════════════════════════════════════
#  L5: 合并去重
# ═══════════════════════════════════════════════════════════

def consolidate_memories(memory_dir: Path, threshold: int,
                         client: Anthropic, model: str) -> None:
    """记忆数 ≥ threshold 时 LLM 合并去重。"""
    files = _list_memory_files(memory_dir)
    if len(files) < threshold:
        return

    catalog = "\n\n".join(
        f"## {f['filename']}\nname: {f['name']}\ndescription: {f['description']}\n{f['body']}"
        for f in files
    )

    prompt = (
        "Consolidate the following memory files. Rules:\n"
        "1. Merge duplicates into one\n"
        "2. Remove outdated/contradicted memories\n"
        "3. Keep the total under 30 memories\n"
        "4. Preserve important user preferences above all\n"
        "Return a JSON array. Each item: {name, type, description, body}.\n\n"
        f"{catalog[:16000]}"
    )

    try:
        response = client.messages.create(
            model=model, messages=[{"role": "user", "content": prompt}], max_tokens=3000)
        text = _extract_text(response.content).strip()
        match = re.search(r"\[.*\]", text, re.DOTALL)
        if not match:
            return
        items = json.loads(match.group())

        # 删除所有旧文件
        for f in memory_dir.glob("*.md"):
            if f.name != "MEMORY.md":
                f.unlink()

        for mem in items:
            name = mem.get("name", f"memory-0")
            mem_type = mem.get("type", "user")
            desc = mem.get("description", "")
            body = mem.get("body", "")
            if desc and body:
                write_memory_file(name, mem_type, desc, body, memory_dir)

        print(f"\033[33m[Memory: consolidated {len(files)} → {len(items)} memories]\033[0m")
    except Exception:
        pass
