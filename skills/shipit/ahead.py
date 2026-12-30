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
import decisions_md  # noqa: E402
import owner_guides  # noqa: E402
import terminal  # noqa: E402
from implementme_md import questions_none  # noqa: E402
from plan_md import find_wave, parse_plan  # noqa: E402
from roles import CLONE, start_command  # noqa: E402
from run_lock import lock_path  # noqa: E402
from run_record import corrected  # noqa: E402
from terminal import BOLD, YELLOW, Page  # noqa: E402
from wave import LIMIT  # noqa: E402

HEADER = re.compile(r"^### Chunk (\d+): (.*?) \| status: (\w+)")
RESTS = re.compile(r"\(rests on ([TD]-\d+): ")  # not a mark that names another repo
ANY_MARK = re.compile(r"(?i)\(\s*rests\s+on\b[^)]{0,40}")
GOOD_MARK = re.compile(r"\(rests on ((?![TD]-\d)[\w./-]+ )?[TD]-\d+: ")  # the optional word is another repo
SESSIONS = ("grill", "architecture")
START_TIME = 300  # seconds that a new /irs:shipit can need before its wave has the lock: it updates the skills first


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
    return [i for c in chunks if c["status"] == "ready" for i in c["items"] if i["owner"] and not i["done"] and done.issuperset(i["deps"])]


def needs(tid, items):
    """Each item that must be merged before this one, also through other items."""
    seen, left = set(), list(items[tid]["deps"])
    while left:
        if (d := left.pop()) not in seen:
            seen.add(d)
            left += items[d]["deps"] if d in items else []
    return seen


def problems(text, chunk=None, decisions=""):
    """One line for each `rests on` mark that the planning session cannot check at the correct time. decisions: the text of docs/decisions.md."""
    out, chunks = [], parse_plan(text)
    items = {i["id"]: i for c in chunks for i in c["items"]}
    in_force = decisions_md.rows(decisions_md.table(decisions, text))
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


def report(text, folder, chunk, decisions=""):
    """One chunk, for /irs:ready: its next session, and each problem of its marks."""
    lines = []
    for c in (c for c in draft_chunks(text) if c["n"] == chunk):
        listed = "" if c["next"] == "ready" else f"{c['questions']} questions listed, and a session finds more. "
        lines.append(f"- Chunk {c['n']} ({c['name']}): next is /irs:{c['next']}. {listed}Start: {start_command(folder, c['next'], f'chunk {c['n']}')}")
    found = problems(text, chunk, decisions)
    return "\n".join((lines or ["No draft chunk: nothing to answer now."]) + (["Problems:"] + [f"- {p}" for p in found] if found else []))


JOBS = {"grill": "Answer questions", "architecture": "Choose the design", "ready": "Check the plan"}


def page(text, folder, common, branches=(), decisions="", window=None):
    """What the owner can do now, as a short list. branches: a draft chunk with a `plan-chunk-N` branch waits for the merge of its plan PR.
    window: (True when a window has the first session, the text about it), or None."""
    out, n = Page(terminal.width(), terminal.color()), 0

    def step(title):
        nonlocal n
        n += 1
        out.gap()
        out.add(title, f"  {n}. ", BOLD)

    drafts, tasks = draft_chunks(text)[:2], owner_tasks(text)
    if not drafts and not tasks:
        out.gap()
        out.add("No draft chunk: nothing to answer now.")
    else:
        out.heading("WHILE IT BUILDS, YOU CAN", YELLOW)
    for i, c in enumerate(drafts):
        waits = f"plan-chunk-{c['n']}" in branches
        step(f"{'Merge the plan PR' if waits else JOBS[c['next']]}: {c['name']}")
        pad = "     "
        if waits:
            out.add("Its plan is ready on GitHub. Merge its PR. You closed that PR, and you do not want its answers -> run:", pad)
            out.exact(f"git branch -D plan-chunk-{c['n']}", pad)
        elif c["next"] != "ready":
            listed = f"{c['questions']} question{'' if c['questions'] == 1 else 's'} so far. " if c["questions"] else ""
            out.add(f"{listed}The session can find more." if listed else "The session finds the questions.", pad)
        if i == 0 and window:
            out.add(window[1], pad)
        elif i and window and window[0]:
            out.add("It starts in the same terminal after the first one.", pad)
        if not waits and not (window and window[0]):
            out.exact(start_command(folder, c["next"], f"chunk {c['n']}"), pad)
    for i in tasks:
        step(i["name"])
        guide, file = owner_guides.saved(common, i["id"])
        if guide:
            out.add(f"{guide['time'].split('. ')[0].rstrip('.')}. All {len(guide['steps']) + 1} steps (q closes them):", "     ")
            out.exact(f"less {file.relative_to(folder) if file.is_relative_to(folder) else shlex.quote(str(file))}", "     ")
        else:
            out.add("Only you can do this. shipit writes the steps at the end of this run.", "     ")
    if found := problems(text, None, decisions):
        out.heading("PROBLEMS IN PLAN.MD", YELLOW)
        for p in found:
            out.add(p, "  - ")
    return out.text()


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
    """Open a terminal window with the next session. Return (True when a window has it, one text for the owner), or None."""
    drafts = draft_chunks(plan.read_text())
    if not drafts:
        return None
    if sys.platform != "darwin":
        return False, "shipit opens a window only on a Mac. Start this session yourself:"
    held = lock(plan.parent)
    if not held:
        return True, "A session of this repo is already open, in a window or in shipit home. Continue there."
    script = Path(held.name).with_name("next-session.command")
    held.close()
    where, problem = open_terminal(script, [sys.executable, str(Path(__file__).resolve()), "--plan", str(plan), "--session"], plan.parent, f"shipit: chunk {drafts[0]['n']}")
    if problem:
        return False, f"No window opened ({problem}). Start this session yourself:"
    if f"plan-chunk-{drafts[0]['n']}" in plan_branches(plan.parent):
        return True, f"A new {where} waits until you merge it. Then the next session starts there."
    return True, f"It is open in a new {where}. Type /exit there when you are done."


def update_main(folder):
    """Get the newest main, and keep the edits that are not committed. Return the problem, or an empty string."""
    for cmd in (["checkout", "-q", "main"], ["fetch", "-q"], ["merge", "-q", "--ff-only", "--autostash", "origin/main"]):
        r = subprocess.run(["git", *cmd], cwd=folder, capture_output=True, text=True)
        if r.returncode:
            return r.stderr.strip()
    files = subprocess.run(["git", "diff", "--name-only", "--diff-filter=U"], cwd=folder, capture_output=True, text=True).stdout.split()
    return f"These files conflict: {', '.join(files)}. The edits are also in `git stash list`." if files else ""


def on_main(folder):
    return subprocess.run(["git", "branch", "--show-current"], cwd=folder, capture_output=True, text=True).stdout.strip() == "main"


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

    def place(self, tid, other):
        """(the main folder of the repo that builds the item, its worktree, its run dir). other: the name of that repo when it is not this one."""
        root = self.folder.parent / other if other else self.folder
        wt = root.parent / f"{root.name}-worktrees" / (f"{self.name}-{tid}" if other else tid)
        return root, wt, (root / ".git" if other else self.common) / "shipit" / tid

    def corrected(self, tid, other):
        """The hash of the corrected plan of a failed item, or "" (run_record.py)."""
        _, wt, run_dir = self.place(tid, other)
        return corrected(run_dir, wt)

    def needs_owner(self, tid, other, limited=False):
        """True when a wave left this item for the owner: a build that is not clean, a plan with questions, or no clone of its repo (other).
        limited: only a usage limit stopped the item, so its worktree and report are not work for the owner. wave.py continues that build."""
        root, wt, run_dir = self.place(tid, other)
        if not (root / ".git").exists():
            return True
        plan = wt / "IMPLEMENTME.md"
        failed = not limited and wt.exists() and (run_dir / "report.md").exists() and not self.corrected(tid, other)
        return failed or (plan.exists() and not questions_none(plan.read_text()))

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
        by_hand = f"Start it yourself: {start_command(self.folder, 'shipit')}"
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


def merge_plan(plan, n, merge=True, head=None):
    """The step for a draft chunk with a plan branch: get the newest main, then merge the plan PR if the chunk is still a draft. merge False: only get main.
    Return (the problem with main or "", the merged PR or "", why shipit did not merge or "").
    head: only shipit home gives it: the commit of the local plan branch, or "". Then only a PR with this commit merges,
    and the folder never leaves another branch of the owner: there it does nothing and returns None."""
    if head is not None and not on_main(plan.parent):
        return None
    if problem := update_main(plan.parent):  # the owner can have merged it on GitHub already
        return problem, "", ""
    if not merge or n not in [d["n"] for d in draft_chunks(plan.read_text())]:
        return "", "", ""
    merged, why = plan_pr.merge_chunk(n, plan.parent, head=head)  # /irs:ready merges it. This is for a plan PR that is still open
    if not merged:
        return None if head is not None and not on_main(plan.parent) else ("", "", why)
    if head is not None and not on_main(plan.parent):  # the owner changed the branch while the checks ran
        return "", why, ""
    return update_main(plan.parent), why, ""  # else the old plan.md shows the chunk as a draft, and ready starts again


def sessions(plan, roles):
    """Start one session after the other, until no draft chunk is left or the owner closes the window."""
    held = lock(plan.parent)  # keep the name: the lock is free when the file closes
    if not held:
        sys.exit("A session of this repo is already open, in a window or in shipit home.")
    before, builds, planned = None, Builds(plan.parent, roles), None  # planned: the chunk of the session that ended

    def start_builds():
        """Only after a session: at the start of this window, the shipit that opened it can start its own wave."""
        if planned is not None and (said := builds.start(planned not in [d["n"] for d in draft_chunks(plan.read_text())])):
            print(terminal.fit(f"\n{said}"), flush=True)

    while drafts := draft_chunks(plan.read_text()):
        c = drafts[0]
        n, step = c["n"], (c["n"], c["next"])
        if f"plan-chunk-{n}" in plan_branches(plan.parent):
            problem, merged, why = merge_plan(plan, n)
            if merged:
                print(terminal.fit(f"\nshipit merged the plan PR of chunk {n} ({merged})."), flush=True)
            if problem:
                sys.exit(f"Cannot get the newest main: {problem}")
            before = None
            if not why:
                continue
            start_builds()  # the items of the other chunks do not wait for this PR
            input(terminal.fit(f"\nMerge the plan PR of chunk {n} ({c['name']}) on GitHub. shipit did not merge it: {why}. Then press Enter here. "
                  f"(You closed that PR, and you do not want its answers: git branch -D plan-chunk-{n})\n"))
            continue
        start_builds()
        if step == before:
            input(terminal.fit(f"\n/irs:{c['next']} for chunk {n} is not finished. Press Enter to open it again, or close this window.\n"))
        before = step
        print(terminal.fit(f"\nChunk {n} ({c['name']}): /irs:{c['next']}. Type /exit when the session is finished. The next one starts here."), flush=True)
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
    decisions = plan.parent / decisions_md.FILE
    text, rows = plan.read_text(), decisions.read_text() if decisions.exists() else ""
    if a.chunk is not None:
        print(report(text, plan.parent, a.chunk, rows))
    else:
        common = (plan.parent / command_output(plan.parent, "git", "rev-parse", "--git-common-dir")).resolve()
        print(page(text, plan.parent, common, plan_branches(plan.parent), rows, open_window(plan) if a.open else None))


if __name__ == "__main__":
    main()
