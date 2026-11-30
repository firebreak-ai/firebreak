"""session_logs.py: facts about the Claude Code sessions that worked in a project during a time window.

Claude Code keeps one log file per session, as JSON lines, under `<config>/projects/<project path with every
character other than a letter or digit turned into '-'>/`, and one file per subagent in `<session>/subagents/`.
The format is not documented and changes between versions, so this reader counts what it recognises, reports how
many lines it could not read, and never raises: a retrospective with fewer facts beats a failed finish.

The facts are counts and failures a script can read without judging anything: time span, sessions and subagents,
tokens by model, compactions, operator interruptions, rejected tool calls, and each failed tool call.
Standard library only.
"""

import datetime
import json
import os
import pathlib
import re

FAILURES_SHOWN = 40
INTERRUPTED = "[Request interrupted by user"
REJECTED = "doesn't want to proceed with this tool use"


def log_folder(root):
    config = pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude")
    return config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(root))


def parse_time(text):
    try:
        return datetime.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None


def read_records(path, start, end):
    """The records of one log file that fall inside the window, and how many lines could not be read."""
    records, unreadable = [], 0
    for line in path.read_text(errors="replace").splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            unreadable += 1
            continue
        at = parse_time(record.get("timestamp")) if isinstance(record, dict) else None
        if at and start <= at <= end:
            records.append(record)
    return records, unreadable


def blocks(record):
    content = (record.get("message") or {}).get("content")
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def first_line(content):
    if isinstance(content, list):
        content = " ".join(b.get("text", "") for b in content if isinstance(b, dict))
    text = str(content or "").strip()
    return (text.splitlines() or [""])[0][:160]


class Facts:
    def __init__(self):
        self.sessions, self.subagents, self.unreadable, self.compactions = 0, 0, 0, 0
        self.interruptions, self.rejected, self.first, self.last = 0, 0, None, None
        self.tokens, self.failures, self.tool_names, self.counted = {}, [], {}, set()

    def add_file(self, path, start, end, subagent):
        if path.stat().st_mtime < start.timestamp():
            return  # last written before the window opened
        records, unreadable = read_records(path, start, end)
        if not records:
            return
        self.unreadable += unreadable
        if subagent:
            self.subagents += 1
        else:
            self.sessions += 1
        for record in records:
            self.add_record(record)

    def add_record(self, record):
        at = parse_time(record["timestamp"])
        self.first, self.last = min(filter(None, (self.first, at))), max(filter(None, (self.last, at)))
        if record.get("type") == "system" and record.get("subtype") == "compact_boundary":
            self.compactions += 1
        elif record.get("type") == "assistant":
            self.add_reply(record)
        elif record.get("type") == "user":
            for block in blocks(record):
                self.add_user_block(block, record)
            if isinstance((record.get("message") or {}).get("content"), str):
                self.interruptions += INTERRUPTED in record["message"]["content"]

    def add_reply(self, record):
        message = record.get("message") or {}
        for block in blocks(record):
            if block.get("type") == "tool_use":
                self.tool_names[block.get("id")] = block.get("name", "?")
        usage, key = message.get("usage"), message.get("id") or record.get("uuid")
        if not isinstance(usage, dict) or key in self.counted:
            return  # one reply can span several records that repeat its usage
        self.counted.add(key)
        sums = self.tokens.setdefault(message.get("model", "unknown"), {"input": 0, "output": 0})
        sums["input"] += sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        sums["output"] += usage.get("output_tokens") or 0

    def add_user_block(self, block, record):
        if block.get("type") == "text":
            self.interruptions += INTERRUPTED in block.get("text", "")
        if block.get("type") != "tool_result" or not block.get("is_error"):
            return
        text = first_line(block.get("content"))
        if REJECTED in text:
            self.rejected += 1
        else:
            self.failures.append((record["timestamp"], self.tool_names.get(block.get("tool_use_id"), "?"), text))

    def render(self):
        span = f"{self.first:%Y-%m-%d %H:%M} to {self.last:%Y-%m-%d %H:%M} UTC" if self.first else "no activity"
        lines = [f"- Activity: {span}", f"- Sessions: {self.sessions}; subagents: {self.subagents}",
                 *[f"- Tokens, {model}: {t['input']:,} in, {t['output']:,} out" for model, t in sorted(self.tokens.items())],
                 f"- Compactions: {self.compactions}; operator interruptions: {self.interruptions}; "
                 f"tool calls the operator rejected: {self.rejected}",
                 f"- Failed tool calls: {len(self.failures)}"]
        lines += [f"  - {at} {tool}: {text}" for at, tool, text in sorted(self.failures)[:FAILURES_SHOWN]]
        if len(self.failures) > FAILURES_SHOWN:
            lines.append(f"  - and {len(self.failures) - FAILURES_SHOWN} more")
        if self.unreadable:
            lines.append(f"- Log lines that could not be read: {self.unreadable}")
        return lines


def session_facts(root, start, end):
    """Markdown lines of facts about the sessions in this project between `start` and `end` (ISO times)."""
    try:
        folder = log_folder(root)
        if not folder.is_dir():
            return [f"- No session logs found in {folder}."]
        facts = Facts()
        window = (parse_time(start), parse_time(end) + datetime.timedelta(seconds=1))  # the times are to the second
        for path in sorted(folder.glob("*.jsonl")):
            facts.add_file(path, *window, subagent=False)
        for path in sorted(folder.glob("*/subagents/*.jsonl")):
            facts.add_file(path, *window, subagent=True)
        return facts.render()
    except Exception as error:  # noqa: BLE001 - the facts are a best effort and never stop a finish
        return [f"- The session logs could not be read: {error}"]
