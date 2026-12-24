"""What the owner can answer now, while /irs:shipit builds. Run it from the app repo's main folder: python3 ahead.py [--plan plan.md] [--chunk N | --open | --session]

It reads the plan.md of the folder, with the answers that are not committed. Without --open and --session it uses no network and changes nothing.
For the first 2 draft chunks in build order (or only chunk N) it prints the next session, the listed questions and the command that starts the session.
Then it prints each owner task that can be done now.
Under "Problems" it prints each mark `(rests on T-x: <fact>)` or `(rests on D-x: <fact>)` that is not safe. /irs:ready blocks on those lines.
A mark says: the owner gave an answer that needs this fact, before T-x was built or while D-x was in force. The planning session of the marked item
checks the fact. A mark can name another repo: `(rests on <repo> D-x: <fact>)`. Only the planning session checks that one.

--open also opens a terminal that runs --session: in VS Code beside the terminal of shipit when its extension is installed, else in the Terminal app. One window for each repo: an open one stays.
--session starts the next session (grill, architecture or ready) of the first draft chunk. The session ends -> it starts the one after it.
When a session ends, it also opens a second terminal with /irs:shipit, if an item can build and no wave runs (Builds).
"""

import argparse
import fcntl
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plan_pr  # noqa: E402
from implementme_md import questions_none  # noqa: E402
from plan_md import find_wave, parse_plan  # noqa: E402
from run_lock import lock_path  # noqa: E402
from wave import LIMIT  # noqa: E402

HEADER = re.compile(r"^### Chunk (\d+): (.*?) \| status: (\w+)")
RESTS = re.compile(r"\(rests on ([TD]-\d+): ")  # not a mark that names another repo
ANY_MARK = re.compile(r"(?i)\(\s*rests\s+on\b[^)]{0,40}")
GOOD_MARK = re.compile(r"\(rests on ((?![TD]-\d)[\w./-]+ )?[TD]-\d+: ")  # the optional word is another repo
IN_FORCE = re.compile(r"^\|[^|]*\|([^|]*)\|", re.M)  # the Decision column of the In force table
SESSIONS = ("grill", "architecture")
START_TIME = 300  # seconds that a new /irs:shipit can need before its wave has the lock: it updates the skills first
# The marketplace clone has a fixed path. The plugin's own folder has the version in its name (hooks/role_session.py).
CLONE = Path.home() / ".claude" / "plugins" / "marketplaces" / "irskills" / "skills" / "shipit" / "roles.py"


def draft_chunks(text):
    """Each draft chunk: number, name, the next session (grill, architecture or ready) and the number of open questions."""
    chunks, current = [], None
    for line in text.splitlines():
        if m := HEADER.match(line):
            current = {"n": int(m.group(1)), "name": m.group(2), "status": m.group(3), "open": [], "questions": 0}
            chunks.append(current)
        elif line.startswith("#"):
            current = None
        elif current:
            current["open"] += [s for s in SESSIONS if line.lower().startswith(f"- [ ] {s} session")]
            current["questions"] += bool(re.match(r"- E-\d+", line)) and "(answered" not in line
    # /irs:ready blocks on a question that is left, so such a chunk goes back to architecture.
    return [{**c, "next": (c["open"] or (["architecture"] if c["questions"] else ["ready"]))[0]} for c in chunks if c["status"] == "draft"]


def owner_tasks(text):
    """The open owner tasks of ready chunks whose `after:` items are all done."""
    chunks = parse_plan(text)
    done = {i["id"] for c in chunks for i in c["items"] if i["done"]}
    return [i["line"].removeprefix("- [ ] ").split(" | ")[0] for c in chunks if c["status"] == "ready" for i in c["items"] if i["owner"] and not i["done"] and done.issuperset(i["deps"])]


def needs(tid, items):
    """Each item that must be merged before this one, also through other items."""
    seen, left = set(), list(items[tid]["deps"])
    while left:
        if (d := left.pop()) not in seen:
            seen.add(d)
            left += items[d]["deps"] if d in items else []
    return seen


def problems(text, chunk=None):
    """One line for each `rests on` mark that the planning session cannot check at the correct time."""
    out, chunks = [], parse_plan(text)
    items = {i["id"]: i for c in chunks for i in c["items"]}
    in_force = set(re.findall(r"D-\d+", " ".join(IN_FORCE.findall(text.split("### In force", 1)[-1].split("\n## ", 1)[0]))))
    for c in chunks:
        for i in c["items"] if chunk in (None, c["n"]) else []:
            if i["done"]:
                continue
            for mark in ANY_MARK.finditer(i["line"]):
                if not GOOD_MARK.match(i["line"], mark.start()):
                    out.append(f"{i['id']} has a mark that cannot be read: `{mark.group()}...`. Write one mark for each id, in this form: (rests on T-1: <fact>).")
            for needed in RESTS.findall(i["line"]):
                if needed[0] == "D":
                    if needed not in in_force:
                        out.append(f"{i['id']} rests on {needed}, which is not in force any more. Ask the question again.")
                elif needed not in items:
                    out.append(f"{i['id']} rests on {needed}, which is not in plan.md. Ask the question again.")
                elif items[needed]["done"]:
                    if chunk is None and c["status"] == "ready":
                        continue  # its planning session checks the fact now
                    out.append(f"{i['id']} rests on {needed}, and {needed} is merged. Check the fact in the code, then remove the mark.")
                elif needed not in needs(i["id"], items):
                    out.append(f"{i['id']} rests on {needed}, but it is not after {needed}. It can build before {needed} exists.")
    return out


def report(text, folder, roles, chunk=None, branches=()):
    """branches: the local branches. A draft chunk with a `plan-chunk-N` branch waits for the merge of its plan PR."""
    drafts = [c for c in draft_chunks(text) if chunk in (None, c["n"])][: None if chunk else 2]
    lines = ["Answer now, while shipit builds:" if drafts else "No draft chunk: nothing to answer now."]
    for c in drafts:
        if chunk is None and f"plan-chunk-{c['n']}" in branches:
            lines.append(f"- Chunk {c['n']} ({c['name']}): its plan has a branch plan-chunk-{c['n']}. Merge its plan PR first. You closed that PR, and you do not want the answers on that branch -> git branch -D plan-chunk-{c['n']}")
            continue
        args = f"chunk {c['n']}"
        lines.append(f"- Chunk {c['n']} ({c['name']}): next is /irs:{c['next']}. "
                     f"{'' if c['next'] == 'ready' else str(c['questions']) + ' questions listed, and a session finds more. '}"
                     f"Start: cd {shlex.quote(str(folder))} && python3 {shlex.quote(str(roles))} {c['next']} {shlex.quote(args)}")
    lines += [f"- Owner task: {t}" for t in owner_tasks(text)] if chunk is None else []
    found = problems(text, chunk)
    return "\n".join(lines + (["Problems:"] + [f"- {p}" for p in found] if found else []))


def plan_branches(folder):
    """The local branches of the plan PRs."""
    return subprocess.run(["git", "for-each-ref", "--format=%(refname:short)", "refs/heads/plan-chunk-*"], cwd=folder, capture_output=True, text=True).stdout.split()


def lock(folder):
    """The open lock file of this repo's session window, or None when another window has it. It is free when its process ends."""
    git_dir = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=folder, capture_output=True, text=True, check=True).stdout.strip()
    path = folder / git_dir / "shipit" / "next-session.lock"
    path.parent.mkdir(exist_ok=True)
    f = path.open("w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def open_in_vscode(script, name):
    """Ask the VS Code extension of this repo (folder vscode/) to split the terminal that shipit runs in. True if it opened."""
    if os.environ.get("TERM_PROGRAM") != "vscode":
        return False
    parents = dict(x.split() for x in subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True).stdout.splitlines())
    pids, pid = [], str(os.getpid())
    while pid in parents:  # the shell of the VS Code terminal is one of them: it tells which window
        pids.append(int(pid))
        pid = parents[pid]
    request = Path.home() / ".claude" / "shipit-split" / f"{os.getpid()}.json"
    request.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    part = request.with_suffix(".part")
    part.write_text(json.dumps({"pids": pids, "name": name, "cwd": str(Path.cwd()), "script": str(script)}))
    part.rename(request)  # the extension never sees a file that is not complete
    end = time.time() + 3
    while request.exists() and time.time() < end:
        time.sleep(0.05)
    try:
        request.unlink()
    except FileNotFoundError:
        return True  # the extension took it
    return False


def open_terminal(script, command, folder, name):
    """Run the command in a new terminal. Return (where it opened, the problem or an empty string)."""
    script.write_text(f"#!/bin/zsh\nexport PATH={shlex.quote(os.environ['PATH'])}\ncd {shlex.quote(str(folder))} && exec {shlex.join(command)}\n")
    script.chmod(0o755)
    try:
        if open_in_vscode(script, name):
            return "terminal beside this one", ""
    except (OSError, ValueError):
        pass
    r = subprocess.run(["open", str(script)], capture_output=True, text=True)
    return "window of the Terminal app", r.stderr.strip() or "open failed" if r.returncode else ""


def open_window(plan):
    """Open a terminal window with the next session. Return one line for the owner."""
    drafts = draft_chunks(plan.read_text())
    if not drafts:
        return ""
    if sys.platform != "darwin":
        return "shipit opens a window only on a Mac. Start the first session above yourself."
    held = lock(plan.parent)
    if not held:
        return "A window with the next session is already open. Continue there."
    script = Path(held.name).with_name("next-session.command")
    held.close()
    n = drafts[0]["n"]
    where, problem = open_terminal(script, [sys.executable, str(Path(__file__).resolve()), "--plan", str(plan), "--session"], plan.parent, f"shipit: chunk {n}")
    if problem:
        return f"No window opened ({problem}). Start the first session above yourself."
    first = f"/irs:{drafts[0]['next']}" if f"plan-chunk-{n}" not in plan_branches(plan.parent) else "it waits there if the plan PR is not merged yet"
    return f"A new {where} opened for chunk {n} ({drafts[0]['name']}): {first}. Type /exit there when a session is finished, and the next one starts in the same place."


def update_main(folder):
    """Get the newest main, and keep the edits that are not committed. Return the problem, or an empty string."""
    for cmd in (["checkout", "-q", "main"], ["fetch", "-q"], ["merge", "-q", "--ff-only", "--autostash", "origin/main"]):
        r = subprocess.run(["git", *cmd], cwd=folder, capture_output=True, text=True)
        if r.returncode:
            return r.stderr.strip()
    files = subprocess.run(["git", "diff", "--name-only", "--diff-filter=U"], cwd=folder, capture_output=True, text=True).stdout.split()
    return f"These files conflict: {', '.join(files)}. The edits are also in `git stash list`." if files else ""


def command_output(folder, *cmd):
    """The output of a short command. An error or no answer in 60 seconds raises OSError."""
    try:
        r = subprocess.run(cmd, cwd=folder, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired as e:
        raise OSError(f"{' '.join(cmd[:3])}: no answer") from e
    if r.returncode:
        raise OSError(f"{' '.join(cmd[:3])}: {r.stderr.strip()[-200:]}")
    return r.stdout.strip()


def wave_runs(repo):
    """True when a wave of this GitHub repo, or one of its sessions, has the lock (run_lock.one_wave)."""
    if not (path := lock_path(repo)).exists():
        return False
    with path.open("a+") as f:  # not "w": that deletes the record of the wave that runs
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
    return False


class Builds:
    """Starts /irs:shipit in its own terminal when an item can build. The planning window asks it when a session ends."""

    def __init__(self, folder, roles):
        self.folder, self.roles = folder, roles
        self.common = (folder / command_output(folder, "git", "rev-parse", "--git-common-dir")).resolve()
        self.name, self.tried, self.opened = folder.name, None, None  # (main, items) of the last start, and its time

    def needs_owner(self, tid, other):
        """True when a wave left this item for the owner: a build that is not clean, a plan with questions, or no clone of its repo (other)."""
        root = self.folder.parent / other if other else self.folder
        if not (root / ".git").exists():
            return True
        wt = root.parent / f"{root.name}-worktrees" / (f"{self.name}-{tid}" if other else tid)
        plan, common = wt / "IMPLEMENTME.md", root / ".git" if other else self.common
        return (wt.exists() and (common / "shipit" / tid / "report.md").exists()) or (plan.exists() and not questions_none(plan.read_text()))

    def prs_elsewhere(self, tid, other, repo):
        """The states of the PRs of an item that builds in another repo. The PR body names this plan (build.py, `marker`)."""
        out = command_output(self.folder.parent / other, "gh", "pr", "list", "--state", "all", "--search", f"{tid} in:title", "--json", "state,title,body")
        return {p["state"] for p in json.loads(out) if p["title"].startswith(f"{tid}:") and f"plan.md is in {repo}." in (p["body"] or "")}

    def start(self, chunk_ready):
        """Open the terminal if there is work for it. Return one line for the owner, or an empty string.
        chunk_ready: a chunk became ready in this window. Then an old `wave-stop` file does not count."""
        stopped = (self.common / "shipit" / "wave-stop").exists()
        try:
            command_output(self.folder, "git", "fetch", "-q", "origin")
            main = command_output(self.folder, "git", "rev-parse", "origin/main")
            chunks = parse_plan(command_output(self.folder, "git", "show", "origin/main:plan.md"))
            left = [i for c in chunks if c["status"] == "ready" for i in c["items"] if not i["done"]]
            if not left or (self.opened and time.monotonic() - self.opened < START_TIME):
                return ""
            repo = command_output(self.folder, "gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner")
            self.name = repo.split("/")[-1]
            other = {i["id"]: name for i in left if i["repo"] and (name := i["repo"].split("/")[-1]) != self.name}
            states = {t: self.prs_elsewhere(t, name, repo) for t, name in other.items() if (self.folder.parent / name / ".git").exists()}
            wave = find_wave(chunks, {t for t, s in states.items() if "MERGED" in s})[0]  # the rule of the wave
            items = [t for t in wave if not self.needs_owner(t, other.get(t))]
            if not items or self.tried == (main, items):
                return ""
            if wave_runs(repo):
                if not chunk_ready:
                    return ""
                return "A build still runs, but you stopped it, so it starts no new item. When it ends, start shipit again." if stopped else "A build already runs. It also takes the new items."
            heads = json.loads(command_output(self.folder, "gh", "pr", "list", "--state", "open", "--limit", "100", "--json", "headRefName"))
        except (OSError, ValueError) as e:
            return f"shipit cannot see if an item can build ({e}). To build: start shipit yourself."
        with_pr = {f"T-{m[1]}" for h in heads if (m := re.match(r"t-(\d+)-", h["headRefName"]))} | {t for t, s in states.items() if "OPEN" in s}
        free = [t for t in items if t not in with_pr]
        if not free or len(with_pr) >= LIMIT:
            return ""
        names = f"{', '.join(free)} can build"
        command = [sys.executable, str(self.roles), "shipit"]
        by_hand = f"Start it yourself: cd {shlex.quote(str(self.folder))} && {shlex.join(command)}"
        if (self.common / "irs-approve-plans").exists() or (self.common / "irs-review").is_file():
            return f"{names}. approve-plans is on, and a start approves each plan that waits. So shipit does not start by itself. {by_hand}"
        if stopped and not chunk_ready:
            return f"{names}, but you stopped the last run. {by_hand}"
        if sys.platform != "darwin":
            return f"{names}. {by_hand}"
        where, problem = open_terminal(self.common / "shipit" / "build.command", command, self.folder, "shipit: build")
        if problem:
            return f"{names}, but no window opened ({problem}). {by_hand}"
        self.tried, self.opened = (main, items), time.monotonic()
        return f"{names}. shipit starts in a new {where}. You can continue here."


def sessions(plan, roles):
    """Start one session after the other, until no draft chunk is left or the owner closes the window."""
    held = lock(plan.parent)  # keep the name: the lock is free when the file closes
    if not held:
        sys.exit("A window with the next session is already open for this repo.")
    before, builds, planned = None, Builds(plan.parent, roles), None  # planned: the chunk of the session that ended

    def start_builds():
        """Only after a session: at the start of this window, the shipit that opened it can start its own wave."""
        if planned is not None and (said := builds.start(planned not in [d["n"] for d in draft_chunks(plan.read_text())])):
            print(f"\n{said}", flush=True)

    while drafts := draft_chunks(plan.read_text()):
        c = drafts[0]
        n, step = c["n"], (c["n"], c["next"])
        if f"plan-chunk-{n}" in plan_branches(plan.parent):
            if problem := update_main(plan.parent):  # the owner can have merged it on GitHub already
                sys.exit(f"Cannot get the newest main: {problem}")
            before = None
            if n not in [d["n"] for d in draft_chunks(plan.read_text())]:
                continue
            merged, why = plan_pr.merge_chunk(n, plan.parent)  # /irs:ready merges it. This is for a plan PR that is still open
            if merged:
                print(f"\nshipit merged the plan PR of chunk {n} ({why}).", flush=True)
                if problem := update_main(plan.parent):  # else the old plan.md shows the chunk as a draft, and ready starts again
                    sys.exit(f"Cannot get the newest main: {problem}")
                continue
            start_builds()  # the items of the other chunks do not wait for this PR
            input(f"\nMerge the plan PR of chunk {n} ({c['name']}) on GitHub. shipit did not merge it: {why}. Then press Enter here. "
                  f"(You closed that PR, and you do not want its answers: git branch -D plan-chunk-{n})\n")
            continue
        start_builds()
        if step == before:
            input(f"\n/irs:{c['next']} for chunk {n} is not finished. Press Enter to open it again, or close this window.\n")
        before = step
        print(f"\nChunk {n} ({c['name']}): /irs:{c['next']}. Type /exit when the session is finished. The next one starts here.", flush=True)
        old = signal.signal(signal.SIGINT, lambda *_: None)  # Ctrl+C belongs to the session, not to this loop
        subprocess.run([sys.executable, str(roles), c["next"], f"chunk {n}"], cwd=plan.parent)
        signal.signal(signal.SIGINT, old)
        planned = n
    start_builds()
    print("\nNo draft chunk is left. You can close this window.")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--plan", default="plan.md")
    how = p.add_mutually_exclusive_group()
    how.add_argument("--chunk", type=int)
    how.add_argument("--open", action="store_true")
    how.add_argument("--session", action="store_true")
    a = p.parse_args()
    roles = CLONE if CLONE.exists() else Path(__file__).resolve().with_name("roles.py")
    plan = Path(a.plan).resolve()
    if not plan.exists():
        sys.exit(f"No plan.md in {plan.parent}. Run this in the main folder of the app repo.")
    if a.session:
        try:
            return sessions(plan, roles)
        except (KeyboardInterrupt, EOFError):
            sys.exit("\nStopped. The next /irs:shipit opens this window again.")
    print(report(plan.read_text(), plan.parent, roles, a.chunk, plan_branches(plan.parent)))
    if a.open and (said := open_window(plan)):
        print(said)


if __name__ == "__main__":
    main()
