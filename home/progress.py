"""What the agents do now on one item, or on the comments of one PR: the facts for its page in the window. It only reads.

`steps` are the major steps (item_steps.py). `lines` are the single actions and the texts of the agents: the page keeps them behind `Details`.

The newest actions come from the files of each session. shipit writes `session-<label>-start.json` in the run folder at the start of each session: it names the provider.
A provider whose adapter has `actions()` keeps the events of a session in the run folder (Codex). Claude Code writes its own files in ~/.claude/projects.
An item can have sessions of more than one provider, so the provider of each session decides where its actions come from, not the choice of the owner.
A command, a search or an output can hold a secret, so none of them goes to the window: only the names of the programs and files, and what the agent wrote.
"""

import calendar
import json
import re
import time
from pathlib import Path

import item_steps
import providers
from board import stage
from correction import WORKS, state_file
from plan_md import parse_plan
from repos import ITEM_BRANCH, seconds
from run_record import read_json
from shell import common_dir
from wave_report import PULL

SHOWN, FILES, TAIL = 40, 4, 1_000_000  # the newest actions, the newest sessions, and the last bytes of each session
PROGRAM = re.compile(r"(?:^|[;&|(\n])\s*(?:(?:uv run|npx|pnpm exec) )?(cat|curl|docker|find|gh|git|grep|head|jq|ls|make|node|npm|pnpm|pytest|python3?|rg|ruff|sed|tail|uv|vitest)\b")
SECRET = re.compile(r"\b(?:sk-|gh[a-z]_|github_pat_|xox[a-z]-|AKIA)[\w-]+|\bBearer\s+\S+|(?i:\b\w*(?:token|secret|password|api[_-]?key)\w*[\"']?\s*[=:]\s*)\S+|\b[A-Za-z0-9]{32,}\b")
READS = {"cat", "find", "grep", "head", "ls", "rg", "tail"}
GROUPS = {"done": "merged", "waits": "starts after a merge", "next": "can start"}


def when(text):
    """A time of Claude Code or of state.json, for example 2026-12-28T16:31:42.574Z, in seconds. No time -> 0."""
    try:
        return calendar.timegm(time.strptime(str(text)[:19], "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return 0


def action(name, given, folder):
    """What a tool does, in plain words."""
    if path := given.get("file_path"):
        path = Path(str(path))
        return f"{'Reads' if name == 'Read' else 'Changes'} {path.relative_to(folder) if path.is_relative_to(folder) else path.name}"
    if name == "Bash":
        programs = list(dict.fromkeys(PROGRAM.findall(str(given.get("command", "")))))
        return "Runs a command" if not programs else "Reads files" if READS.issuperset(programs) else f"Runs {', '.join(programs)}"
    return "Searches the code" if name in ("Grep", "Glob") else f"Uses {name}"


def actions(file, folder):
    """The actions at the end of one session file. The session writes the file now, so the first and the last line can be a part of a line."""
    with file.open("rb") as f:
        f.seek(max(0, file.stat().st_size - TAIL))
        lines = f.read().decode(errors="replace").splitlines()
    out = []
    for line in lines:
        if '"assistant"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if not isinstance(d, dict) or d.get("type") != "assistant" or d.get("entrypoint", "sdk-cli") != "sdk-cli":  # another entrypoint: the owner works there in a terminal
            continue
        for n, part in enumerate(d["message"]["content"]):
            said = str(part.get("text") or "").strip()
            if part.get("type") == "tool_use":
                text = action(part["name"], part.get("input") or {}, folder)
            elif said and not said.startswith("{"):  # JSON is the answer for the script
                text = SECRET.sub("(hidden)", said)[:400]
            else:
                continue
            out.append({"id": f"{d.get('uuid')}-{n}", "at": when(d.get("timestamp")), "text": text, "said": bool(said)})
    return out


def newest(folder, since, chats, runs=()):
    """The newest actions of the agents in a folder since a time. chats: the sessions of the chats of the app, which are no agents of shipit. runs: the run folders of shipit for this work."""
    home = Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(folder))
    files = sorted(((p.stat().st_mtime, p) for p in home.glob("*.jsonl") if p.stem not in chats), reverse=True)
    found = [a for at, p in files[:FILES] if at >= since for a in actions(p, folder) if a["at"] >= since]
    return sorted(found + recorded(runs, since, folder), key=lambda a: a["at"])[-SHOWN:]


def started(runs, since):
    """The sessions that shipit started in these run folders since a time, oldest first: [(the time, {provider, model}, the file of the session JSON)]."""
    found = [(p.stat().st_mtime, read_json(p) or {}, p.with_name(p.name.replace("-start.json", ".json"))) for run in runs for p in run.glob("session-*-start.json")]
    return sorted((x for x in found if x[0] >= since), key=lambda x: x[0])


def recorded(runs, since, folder):
    """The actions of the sessions whose provider keeps its events in the run folder. The adapter of the provider reads them."""
    out = []
    for _, start, file in started(runs, 0):  # a session that started before `since` can still write
        adapter, events = providers.adapter(providers.of_session(start)), file.with_name(f"{file.stem}-events.jsonl")
        if not hasattr(adapter, "actions") or not events.exists() or events.stat().st_mtime < since:
            continue
        with events.open("rb") as f:
            f.seek(max(0, events.stat().st_size - TAIL))
            lines = f.read().decode(errors="replace").splitlines()
        for a in adapter.actions(lines):  # the events have no time: the time of the file keeps the order of the sessions
            said = str(a.get("said") or "").strip()
            if "said" in a and (not said or said.startswith("{")):  # JSON is the answer for the script
                continue
            out.append({"id": f"{events.parent.name}-{file.stem}-{a['id']}", "at": events.stat().st_mtime, "text": SECRET.sub("(hidden)", said)[:400] if said else action(a["name"], a["given"], folder), "said": bool(said)})
    return out


def runs_now(runs, since, works):
    """The name of the provider that runs the newest session, for the owner. "": no agent works, or no session started yet."""
    known = started(runs, since) if works and since else []
    return providers.name(providers.of_session(known[-1][1])) if known else ""


def of_item(repo, look, tid, chats):
    """The facts of an item of plan.md. A fact that is not known is empty."""
    row = next((r for r in look["rows"] if r["item"] == tid), {})
    item = next((i for c in parse_plan(repo.plan()) for i in c["items"] if i["id"] == tid), None)
    if not row and not item:
        raise ValueError(f"{tid} is not in {repo.name}")
    works, began = row.get("group") == "works", seconds(look["started"])
    task, _, done = re.sub(r"^- \[.\] T-\d+: ", "", item["line"]).partition(" | done: ") if item else ("", "", "")
    pull = PULL.search(row.get("detail", ""))
    url = pull[0] if pull else next((p["url"] for p in repo.prs or [] if (m := ITEM_BRANCH.match(p["headRefName"])) and f"T-{m[1]}" == tid), "")
    other = item["repo"].split("/")[-1] if item and item["repo"] else ""  # wave.py builds the item there
    folder = repo.folder.parent / f"{other or repo.name}-worktrees" / (f"{repo.name}-{tid}" if other else tid)
    run_dir = (common_dir(folder) if folder.is_dir() else repo.common) / "shipit" / tid
    asks = any(c["id"] == f"{repo.name}:{tid}" and c.get("state") in ("needs you", "andon") for c in look.get("cards", []))
    started_at = when((read_json(run_dir / "state.json") or {}).get("started"))
    return {"steps": item_steps.of_item(run_dir, folder / "IMPLEMENTME.md", started_at, asks), "name": row.get("name") or item["name"], "repo": repo.name, "item": tid, "works": works, "word": row["word"] if works else GROUPS.get(row.get("group"), "not in this run any more"),
            "since": row.get("since", 0), "run": began, "task": task, "done": done, "url": url, "lines": newest(folder, began, chats, [run_dir]) if began else [], "provider": runs_now([run_dir], began, works)}


def of_conflict(repo, number, row, chats):
    """The facts of the agent that corrects the conflict or the failed check of a PR. row: its row under Working."""
    kind = row.get("kind", "conflicts")
    file, checks = state_file(repo.common, number, kind), kind == "checks"
    pr, state = next(p for p in repo.prs if str(p["number"]) == number), read_json(file) or {}
    began = state.get("at", 0) if state.get("state") == WORKS else 0
    runs = list(file.parent.glob(f"{number}-*"))
    return {"steps": item_steps.of_conflict(file.parent, number, began), "name": pr["title"], "repo": repo.name, "item": "", "works": True, "word": row["word"], "since": 0, "run": began, "url": pr["url"], "done": "The checks on GitHub pass, or you get the reason" if checks else "GitHub shows no conflict, or you get a question",
            "task": "Correct the cause of the failed check, and push to the branch of the PR" if checks else "Merge main into the branch of the PR, and keep the work of both sides", "provider": runs_now(runs, began, True),
            "lines": newest(repo.folder.parent / f"{repo.name}-worktrees" / f"{'checks' if checks else 'conflict'}-{number}", began, chats, runs) if began else []}


def of_comments(repo, number, run, chats):
    """The facts of the agents that correct a PR. run: what Runs.active() says about them, or None when they ended."""
    pr = next((p for p in repo.prs or [] if str(p["number"]) == number), None)
    branch = ITEM_BRANCH.match(pr["headRefName"]) if pr else None
    tid, began, word = f"T-{branch[1]}" if branch and branch[1] else "", run["since"] if run else 0, "starts" if run else "ended"
    states = [p for p in (repo.common / "shipit" / tid).glob("comments-*/state.json") if p.stat().st_mtime >= began] if run and tid else []
    if states and (steps := (read_json(max(states, key=lambda p: p.stat().st_mtime)) or {}).get("agents")):
        label = list(steps)[-1]
        word = "corrects the PR" if label.startswith("impl") else stage("runs", label)[1]
    steps = item_steps.of_comments(repo.common / "shipit" / tid, began) if tid else []
    runs = [p.parent for p in states]
    return {"steps": steps, "name": f"Your comments on PR {number}", "repo": repo.name, "item": tid, "works": bool(run), "word": word, "since": 0, "run": began, "provider": runs_now(runs, began, bool(run)),
            "task": f"Correct the PR as your comments say: {pr['title']}" if pr else "", "done": "", "url": pr["url"] if pr else f"https://github.com/{repo.github}/pull/{number}",
            "lines": newest(repo.folder, began, chats, runs) if run else []}
