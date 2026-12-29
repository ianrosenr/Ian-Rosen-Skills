"""The steps of each task that only the owner can do. An agent (rules/modes/owner-guide.md) writes them one time, and wave_report.py prints them.

`.git/shipit/owner-<item>.json` keeps them. The line of the item, a decision that it names or the text of the agent changed -> the agent writes them again.
"""

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, wait

from agent_input import block, message
from contracts import MODES
from plan_md import parse_plan
from run_record import read_json, write_json
from sessions import headless, stop_all
from shell import Stop, run

MODE = "owner-guide"


def guide_of(reply):
    """The guide in the reply of the agent, or None when it has another form."""
    try:
        guide = json.loads(reply[reply.index("{"):reply.rindex("}") + 1])
        steps = [{"do": str(s["do"]), "link": str(s.get("link") or ""), "commands": [str(c) for c in s.get("commands") or []], "see": str(s.get("see") or "")} for s in guide["steps"]]
        return {**{k: str(guide.get(k) or "") for k in ("why", "time", "cost")}, "steps": steps, "not_checked": [str(x) for x in guide.get("not_checked") or []]} if steps else None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def prompt(item, items, decisions, top):
    """The input of the agent, from the texts of main."""
    needed = [items[t] for t in item["deps"] if t in items]
    named = set(re.findall(r"\bD-\d+\b", item["line"]))
    rows = [row for row in decisions.splitlines() if row.startswith("|") and named & {cell.strip() for cell in row.split("|")}]
    clones = [str(top.parent / name) for name in sorted({i["repo"].split("/")[-1] for i in needed if i["repo"]}) if (top.parent / name / ".git").exists()]
    return message(block("item", item["line"]), block("decisions", "\n".join(rows) or "- none"), block("needed items", "\n".join(i["line"] for i in needed) or "- none"),
                   other_clones=", ".join(clones) or "none", main_folder=top)


def saved(common, tid):
    """(the guide that a run saved, the file with its steps), or (None, the file)."""
    folder = common / "shipit"
    file = folder / f"owner-{tid}.txt"
    return ((read_json(folder / f"owner-{tid}.json") or {}).get("guide") if file.exists() else None), file


def add(top, common, out, show):
    """Put the guide of each owner task in its summary line (`guide`). A guide that cannot be written never stops the end of the run."""
    tasks = [s for s in out["items"] if s["state"] == "owner task"]
    if not tasks:
        return
    folder = top.parent / f"{top.name}-worktrees" / "owner-guide"
    try:
        plan = run("git", "show", "origin/main:plan.md", cwd=top)
        items = {i["id"]: i for c in parse_plan(plan) for i in c["items"]}
        decisions = run("git", "show", "origin/main:docs/decisions.md", cwd=top, check=False)
        todo = []
        for s in tasks:
            s["line"] = items[s["item"]]["line"]
            text = prompt(items[s["item"]], items, decisions, top)
            key = hashlib.sha256(f"{MODES[MODE]['version']}\n{text}".encode()).hexdigest()
            before = read_json(common / "shipit" / f"owner-{s['item']}.json") or {}
            if before.get("key") == key:
                s["guide"] = before["guide"]
            else:
                todo.append((s, text, key))
        if not todo or (common / "shipit" / "wave-stop").exists():
            return
        show("shipit", "note", f"shipit writes the steps for {len(todo)} of your own tasks. This takes some minutes, one time for each task.")
        run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)  # of a run that was killed
        run("git", "worktree", "add", "-q", "--detach", str(folder), "origin/main", cwd=top)
    except (Stop, KeyError) as e:
        show("shipit", "note", f"No steps for your own tasks: {e}")
        return

    def write(s, text, key):
        file = common / "shipit" / f"owner-{s['item']}-session.json"
        ok, said, stats = headless(folder, MODE, text, file)
        s.setdefault("sessions", {})["guide"] = stats
        if ok and (guide := guide_of(str((read_json(file) or {}).get("result") or ""))):
            write_json(common / "shipit" / f"owner-{s['item']}.json", {"key": key, "guide": guide})
            s["guide"] = guide
        else:
            show("shipit", "note", f"No steps for {s['item']}: {said[-200:] or 'the agent gave no answer'}")

    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(write, *t) for t in todo]
        try:
            wait(jobs)
        except KeyboardInterrupt:  # the end text must still come
            stop_all()
    run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)
