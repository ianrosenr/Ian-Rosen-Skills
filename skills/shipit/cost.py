#!/usr/bin/env python3
"""Cost breakdown of one /irs:shipit run, for R/report.md. It reads the session files of Claude Code: build.py gives it only those (`transcript` in the adapter of each provider).

Usage: python3 cost.py <IMPLEMENTME.md> <run dir R> <label>=<transcript.jsonl | agent id | session id> ...
Labels match the JSON files in R: impl-1, review-1, security-1, impl-2, review-2.

Each tool result stays in the agent's context. The next call writes it to the
cache, and every call after that reads it again. "carried" = its tokens x those reads.
Each step's size is exact: the growth of the prompt from one call to the next.
Inside a step with several results, the split is an estimate: text = characters / 4,
an image = width x height / 750 after the API scales it down.
"""

import base64
import json
import re
import struct
import sys
from datetime import datetime
from pathlib import Path

LONG = 2000  # tokens: a command output above this is a fluff candidate
CHECK = re.compile(
    r"pytest|ruff|mypy|build\.sh|tsc\b|npm (run )?test|cargo test|go test"
)
READ_CMD = re.compile(r"^\s*(cd [^;&]+[;&]+\s*)?(cat|sed|head|tail|less|nl|awk)\b")
LEAD_CD = re.compile(r"^\s*cd [^;&\n]+(?:;|&&|\n)\s*")  # the worktree path says nothing about the step
PATH = re.compile(r"[\w.\-/]+\.[A-Za-z0-9]{1,5}\b")
FLUFF = ("reread", "unlisted read", "error", "long output")


def image_tokens(source: dict) -> int:
    """Estimate the tokens of one base64 image block from its PNG size."""
    try:
        head = base64.b64decode(source.get("data", "")[:48])
        w, h = struct.unpack(">II", head[16:24])
    except (ValueError, struct.error):
        return 1600
    scale = min(1.0, 1568 / max(w, h), (1_150_000 / (w * h)) ** 0.5)
    return int(w * scale * h * scale / 750)


def estimate(content) -> int:
    """Estimate the tokens of one tool result."""
    if isinstance(content, list):
        total = 0
        for block in content:
            if isinstance(block, dict) and block.get("type") == "image":
                total += image_tokens(block.get("source") or {})
            else:
                total += len(json.dumps(block)) // 4
        return total
    return len(json.dumps(content)) // 4


def listed_paths(implementme: Path, run_dir: Path, label: str) -> set[str]:
    """Paths the agent was told to read or touch, or said it read."""
    paths = {
        "IMPLEMENTME.md",
        "AGENTS.md",
        "reviewer-tiers.md",
        "reviewer-ui.md",
        "page-update.md",
        "page-instructions.md",
    }
    for line in implementme.read_text().splitlines():
        if re.match(r"\s*- (touch|read|reuse)", line):
            paths |= {p.split(":")[0] for p in re.findall(r"`([^`]+)`", line)}
    result = run_dir / f"{label}.json"
    if result.exists():
        # raw_decode: an agent sometimes adds notes after its JSON.
        data, _ = json.JSONDecoder().raw_decode(result.read_text().lstrip())
        paths |= set(data.get("read", []))
    touched_dirs = {str(Path(p).parent) for p in paths if "/" in p}
    paths |= {f"{d}/README.md" for d in touched_dirs}
    return paths


def is_listed(path: str, listed: set[str]) -> bool:
    if ".git/shipit/" in path or re.search(r"(impl|review|comments)-\d+\.json$", path):
        return True  # the run's own files
    return any(path.endswith(p) or p.endswith(path) for p in listed)


def classify(
    name: str, inp: dict, error: bool, tokens: int, listed: set[str], seen: set[str]
) -> tuple[str, str]:
    """Return (what, tag) for one tool call."""
    if name == "Read":
        path = inp.get("file_path", "")
        short = "/".join(path.split("/")[-2:])
        if error:
            return f"Read {short}", "error"
        if path in seen:
            return f"Read {short}", "reread"
        seen.add(path)
        return f"Read {short}", "needed" if is_listed(path, listed) else "unlisted read"
    if name in ("Edit", "Write", "MultiEdit"):
        return (
            f"{name} {Path(inp.get('file_path', '')).name}",
            "error" if error else "edit",
        )
    if name == "Bash":
        raw = inp.get("command", "")
        cmd = " ".join(
            raw.split("<<")[0].split()
        )  # heredoc bodies are data, not commands
        step = " ".join(LEAD_CD.sub("", raw).split())[:70]
        what = "Bash " + step.replace("|", "\\|")  # the name goes in a table cell
        if error:
            return what, "error"
        if "<<" in raw and re.search(r"(cat|tee)\s+>|python3? -", cmd):
            tag = "edit"
        elif CHECK.search(cmd):
            tag = "check"
        elif (
            cmd.startswith(("git", "cd"))
            and " git " in f" {cmd} "
            and not READ_CMD.search(cmd)
        ):
            tag = "git"
        elif READ_CMD.search(cmd) or re.search(r"\bgrep\b", cmd):
            files = [
                p
                for p in PATH.findall(cmd)
                if "/" in p or p.endswith((".md", ".py", ".json", ".toml"))
            ]
            new = [p for p in files if p in seen]
            seen.update(files)
            if files and len(new) == len(files):
                tag = "reread"
            elif all(is_listed(p, listed) for p in files):
                tag = "needed"
            else:
                tag = "unlisted read"
        else:
            tag = "command"
        if tag in ("check", "git", "command") and tokens > LONG:
            tag = "long output"
        return what, tag
    return name, "error" if error else "tool"


def harness_parts(row: dict) -> list[tuple[str, int]]:
    """Name and token estimate of a message Claude Code adds (not a tool result)."""
    att = row.get("attachment")
    if row.get("type") == "attachment" and isinstance(att, dict):
        if att.get("type") == "prompt_snapshot":
            return []  # a log copy of the system prompt, not new context
        if att.get("type") == "instructions":
            return [
                (f"instructions {f.get('path', '?')}", len(f.get("content", "")) // 4)
                for f in att.get("files", [])
            ]
        return [(att.get("type", "attachment"), len(json.dumps(att)) // 4)]
    msg = row.get("message") or {}
    if row.get("type") == "user" and isinstance(msg.get("content"), str):
        text = msg["content"]
        name = (
            "system reminder"
            if text.lstrip().startswith("<system-reminder>")
            else "task prompt"
        )
        return [(name, len(text) // 4)]
    return []


def analyse(label: str, transcript: Path, listed: set[str]) -> dict:
    rows = [json.loads(line) for line in transcript.open()]
    calls, uses, items, seen, stamps, start_parts = [], {}, [], set(), [], []
    system_text = 0
    for row in rows:
        att = row.get("attachment")
        if isinstance(att, dict) and att.get("type") == "prompt_snapshot":
            system_text = system_text or len(json.dumps(att.get("systemPrompt"))) // 4
        for name, tokens in harness_parts(row):
            if not calls:
                start_parts.append({"what": name, "tokens": tokens})
            else:
                items.append(
                    {"what": name, "tag": "harness", "tokens": tokens, "at": len(calls)}
                )
        if row.get("timestamp"):
            stamps.append(datetime.fromisoformat(row["timestamp"]))
        msg = row.get("message") or {}
        if row.get("type") == "assistant":
            if msg.get("usage") and msg.get("id") not in {c["id"] for c in calls}:
                calls.append(
                    {"id": msg["id"], "model": msg.get("model", ""), "u": msg["usage"]}
                )
            for block in msg.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    uses[block["id"]] = (block["name"], block.get("input") or {})
        elif row.get("type") == "user" and isinstance(msg.get("content"), list):
            for block in msg["content"]:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    name, inp = uses.get(block.get("tool_use_id"), ("?", {}))
                    tokens = estimate(block.get("content"))
                    what, tag = classify(
                        name, inp, bool(block.get("is_error")), tokens, listed, seen
                    )
                    items.append(
                        {"what": what, "tag": tag, "tokens": tokens, "at": len(calls)}
                    )
    n = len(calls)
    ctx = [
        sum(
            c["u"].get(k, 0)
            for k in (
                "input_tokens",
                "cache_creation_input_tokens",
                "cache_read_input_tokens",
            )
        )
        for c in calls
    ]
    for at in {i["at"] for i in items if 0 < i["at"] < n}:
        step = [i for i in items if i["at"] == at]
        grown = ctx[at] - ctx[at - 1] - calls[at - 1]["u"].get("output_tokens", 0)
        est = sum(i["tokens"] for i in step) or 1
        for i in step:  # scale estimates so the step matches the exact growth
            i["tokens"] = max(0, round(i["tokens"] * grown / est))
    for item in items:
        item["carried"] = item["tokens"] * max(n - item["at"] - 1, 0)
    first = calls[0]["u"] if calls else {}
    start = sum(
        first.get(k, 0)
        for k in (
            "input_tokens",
            "cache_creation_input_tokens",
            "cache_read_input_tokens",
        )
    )

    small = [p for p in start_parts if p["tokens"] < 200]
    start_parts = [p for p in start_parts if p["tokens"] >= 200]
    if small:
        names = ", ".join(sorted({p["what"].split("/")[-1] for p in small}))
        start_parts.append(
            {
                "what": f"small parts ({names})",
                "tokens": sum(p["tokens"] for p in small),
            }
        )
    if system_text:
        start_parts.append({"what": "system prompt text", "tokens": system_text})
    named = sum(p["tokens"] for p in start_parts)
    rest = "tool definitions (rest)" if system_text else "system prompt + tools (rest)"
    start_parts.append({"what": rest, "tokens": max(start - named, 0)})

    def total(key: str) -> int:
        return sum(c["u"].get(key, 0) for c in calls)

    return {
        "label": label,
        "model": calls[0]["model"].replace("claude-", "") if calls else "",
        "calls": n,
        "start": start,
        "start_carried": start * max(n - 1, 0),
        "input": total("input_tokens"),
        "write": total("cache_creation_input_tokens"),
        "output": total("output_tokens"),
        "read": total("cache_read_input_tokens"),
        "minutes": round((max(stamps) - min(stamps)).total_seconds() / 60, 1)
        if stamps
        else 0,
        "items": items,
        "start_parts": start_parts,
    }


def find_transcript(value: str, root: Path | None = None) -> Path:
    """Return the transcript: a file path, or the id of an agent or a headless session to find under root."""
    if Path(value).is_file():
        return Path(value)
    root = root or Path.home() / ".claude" / "projects"
    found = sorted(
        [*root.glob(f"**/agent-{value}.jsonl"), *root.glob(f"*/{value}.jsonl")],
        key=lambda p: p.stat().st_mtime,
    )
    if not found:
        sys.exit(f"cost.py: no file {value!r} and no agent-{value}.jsonl under {root}")
    return found[-1]


def main() -> None:
    implementme, run_dir, pairs = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    agents = []
    for pair in pairs:
        label, transcript = pair.split("=", 1)
        agents.append(
            analyse(
                label,
                find_transcript(transcript),
                listed_paths(implementme, run_dir, label),
            )
        )

    print(
        "Cache read is billed at a much lower rate. Input, cache write and output are billed at the full rate."
    )
    print(
        "start = the agent's first prompt (system prompt, tools, task), paid before any work.\n"
    )
    print(
        "| agent | model | calls | start | input | cache write | output | cache read | minutes |"
    )
    print("|---|---|---|---|---|---|---|---|---|")
    keys = ("calls", "start", "input", "write", "output", "read", "minutes")
    for a in agents:
        print(
            f"| {a['label']} | {a['model']} | "
            + " | ".join(f"{a[k]:,}" for k in keys)
            + " |"
        )
    sums = {k: round(sum(a[k] for a in agents), 1) for k in keys}
    print("| total | | " + " | ".join(f"{sums[k]:,}" for k in keys) + " |\n")

    print(
        "Where the cache read went. carried = tokens x later cache reads. The columns add up to the agent's cache read, within a few percent; own replies 0 = the estimate is a little high.\n"
    )
    print(
        "| agent | start prompt | needed reads and edits | checks and git | fluff candidates | own replies (rest) | fluff share |"
    )
    print("|---|---|---|---|---|---|---|")
    for a in agents:

        def by(tags: tuple[str, ...], a: dict = a) -> int:
            return sum(i["carried"] for i in a["items"] if i["tag"] in tags)

        fluff = by(FLUFF)
        rest = max(
            a["read"] - a["start_carried"] - sum(i["carried"] for i in a["items"]), 0
        )
        print(
            f"| {a['label']} | {a['start_carried']:,} | {by(('needed', 'edit', 'tool', 'harness')):,} | "
            f"{by(('check', 'git', 'command')):,} | {fluff:,} | {rest:,} | {100 * fluff // (a['read'] or 1)}% |"
        )

    print(
        "\nFluff candidates (tags: reread, unlisted read, error, long output). Judge each: keep (why) or cut (skill change).\n"
    )
    print("| agent | step | tokens | carried | tag |")
    print("|---|---|---|---|---|")
    rows = [(a["label"], i) for a in agents for i in a["items"] if i["tag"] in FLUFF]
    for label, i in sorted(rows, key=lambda r: -r[1]["carried"]):
        print(
            f"| {label} | `{i['what']}` | {i['tokens']:,} | {i['carried']:,} | {i['tag']} |"
        )
    if not rows:
        print("| none | | | | |")

    print(
        "\nStart prompt parts (paid on every call). Parts are estimates; the rest is exact.\n"
    )
    print("| agent | part | tokens | carried |")
    print("|---|---|---|---|")
    for a in agents:
        for p in a["start_parts"]:
            carried = p["tokens"] * max(a["calls"] - 1, 0)
            print(f"| {a['label']} | {p['what']} | {p['tokens']:,} | {carried:,} |")

    print("\nAll context items, in order (call = the call after which it entered).\n")
    print("| agent | call | step | tokens | carried | tag |")
    print("|---|---|---|---|---|---|")
    for a in agents:
        for i in a["items"]:
            print(
                f"| {a['label']} | {i['at']} | `{i['what']}` | {i['tokens']:,} | {i['carried']:,} | {i['tag']} |"
            )


if __name__ == "__main__":
    main()
