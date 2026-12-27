"""Reads plan.md: its chunks and items, which items can start, and the check of an item."""

import re

CHUNK = re.compile(r"^### Chunk (\d+): .*?\| status: (\w+)(.*)$")
ITEM = re.compile(r"^- \[([ xX])\] (T-\d+): (.*)$")
AFTER = re.compile(r"\(after: ([^)]*)\)")
MARK = re.compile(r"\s*\((?:(?:after|repo): [^()]*|owner task)\)", re.I)  # not a part of the name of an item
REPO = re.compile(r"\(repo: ([^)]*)\)")
BUILT = re.compile(r"(?m)^(- \[[xX]\] T-\d+: .*) \(pr: [\w./-]+#\d+\)$")  # the PR of a checked item that was built in another repo


def parse_plan(text):
    """Chunks with their items. An item with no `after:` mark depends on the item above it in plan.md."""
    chunks, current, last = [], None, None
    for line in text.splitlines():
        if m := CHUNK.match(line):
            repo = re.search(r"\| repo: (\S+)", m.group(3))
            current = {"n": int(m.group(1)), "status": m.group(2), "repo": repo and repo.group(1), "items": [], "full": False}
            chunks.append(current)
        elif line.startswith("#"):
            current = None  # another heading (for example `### Later`) ends the chunk
        elif (m := ITEM.match(line)) and current:
            after, repo = AFTER.search(m.group(3)), REPO.search(m.group(3))
            if after:
                deps = [] if after.group(1).strip() == "none" else [d.strip() for d in after.group(1).split(",")]
            else:
                deps = [last] if last else []
            current["items"].append({
                "id": m.group(2),
                "line": line,
                "name": re.split(r": | \| ", MARK.sub("", m.group(3)), maxsplit=1)[0].strip(),
                "done": m.group(1) != " ",
                "deps": deps,
                "owner": "owner task" in m.group(3).split(": ", 1)[0].lower(),  # in the short name only
                "repo": repo.group(1) if repo else current["repo"],
            })
            current["full"] = current["full"] or " | done: " in m.group(3)  # /irs:ready cuts it when it shortens a done chunk
            last = m.group(2)
    return chunks


def find_wave(chunks, merged=frozenset()):
    """Return (wave ids, notes for items you must do, finished chunks, tick ids).

    finished: chunks with every item checked that still need a chunk report: `status: ready`, or `status: done`
    with full item lines. shipit sets `done` in the PR that checks the last item; /irs:ready shortens a done chunk later.

    merged: unchecked items whose PR in another repo is merged. They count as done, and the wave's PRs check them.
    """
    items = [i for c in chunks for i in c["items"]]
    done, known = {i["id"] for i in items if i["done"]} | set(merged), {i["id"] for i in items}
    circle = {i["id"]: set(i["deps"]) & known for i in items if i["id"] not in done}  # what stays can never start
    while free := {t for t, deps in circle.items() if not deps & circle.keys()}:
        circle = {t: deps for t, deps in circle.items() if t not in free}
    wave, notes, finished, tick = [], [], [], []
    for c in chunks:
        if c["items"] and all(i["done"] for i in c["items"]) and (c["status"] == "ready" or (c["status"] == "done" and c["full"])):
            finished.append(c["n"])
        if c["status"] != "ready":
            continue
        for i in c["items"]:
            if i["id"] in merged and not i["done"]:
                tick.append(i["id"])
                continue
            if i["id"] in circle:
                notes.append({"item": i["id"], "state": "blocked", "detail": f"it can never start: its `after:` items wait for each other ({', '.join(sorted(circle))}). Correct plan.md"})
                continue
            unknown = [d for d in i["deps"] if d not in known]
            if i["done"] or (not unknown and any(d not in done for d in i["deps"])):
                continue
            if unknown:
                notes.append({"item": i["id"], "state": "blocked", "detail": f"after: {', '.join(unknown)} is not in plan.md"})
            elif i["owner"]:
                notes.append({"item": i["id"], "state": "owner task", "detail": "do it, then check it in plan.md"})
            else:
                wave.append(i["id"])
    return wave, notes, finished, tick


def find_ahead(chunks, wave, done, with_pr):
    """{item: the item that it needs} for each item that can be planned now and not built: all its `after:` items are
    done, except one item of this wave that has an open PR in this repo."""
    ahead = {}
    for i in (i for c in chunks if c["status"] == "ready" for i in c["items"]):
        need = [d for d in i["deps"] if d not in done]
        if not i["done"] and not i["owner"] and len(need) == 1 and need[0] in wave and need[0] in with_pr:
            ahead[i["id"]] = need[0]
    return ahead


def plan_checks(before, after):
    """The items that a PR checks in plan.md, or None when it also changes something else there."""
    ids = {i["id"] for c in parse_plan(after) for i in c["items"] if i["done"]} - {i["id"] for c in parse_plan(before) for i in c["items"] if i["done"]}
    before, after = BUILT.sub(r"\1", before), BUILT.sub(r"\1", after)
    return ids if after.strip() in (check_items(before, ids).strip(), check_items(before, ids, close=False).strip()) else None


def check_items(text, ids, close=True, prs=None):
    """plan.md with these items checked. A ready chunk with each item checked gets `status: done`.
    prs: {item: repo#n} for items built in another repo. The line then gets the mark `(pr: repo#n)`."""
    for tid in ids:
        mark = f" (pr: {prs[tid]})" if tid in (prs or {}) else ""
        text = re.sub(rf"(?m)^- \[ \] {tid}:(.*)$", lambda m: f"- [x] {tid}:{m[1]}{mark}", text)  # noqa: B023
    for c in parse_plan(text) if close else []:
        if c["status"] == "ready" and c["items"] and all(i["done"] for i in c["items"]):
            text = re.sub(rf"(?m)^(### Chunk {c['n']}: .*?\| status: )ready\b", r"\1done", text)
    return text


def plan_landed(main_plan, n):
    """True when main's plan.md shows chunk n as ready or done. A squash merge breaks `git branch --merged`."""
    return any(c["n"] == n and c["status"] in ("ready", "done") for c in parse_plan(main_plan))
