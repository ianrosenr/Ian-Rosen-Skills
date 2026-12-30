"""What each correction of an open PR has: its state file, the guard of the branch, its agent, its push and its comment.
conflict_pr.py and checks_pr.py use it. Each one runs in its own process, in the main folder of the repo.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

import drafts
import run_lock
import usage_stop
from agent_input import block
from agents import Agents
from run_record import End, State
from shell import Stop, common_dir, run

WORKS = "works"
CORRECTED = "corrected"  # the correction is on GitHub
QUESTION = "question"  # only the owner can decide. The branch did not change
FAILED = "failed"  # the branch did not change
WAITS = "waits"  # another agent or the owner uses the branch: no agent started, so a later look tries again
KINDS = {"conflicts": "conflict_pr.py", "checks": "checks_pr.py"}  # the folder of the state files of each correction, and its script
FIELDS = "number,title,body,url,state,headRefName,headRefOid,baseRefName,isCrossRepository"


def state_file(common, number, kind="conflicts"):
    return common / "shipit" / kind / f"{number}.json"


def git(cwd, *args):
    """The output of a git command, or None when it fails."""
    r = subprocess.run(["git", *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    return r.stdout.decode(errors="replace") if r.returncode == 0 else None


def folders(top, branch):
    """The folders on this Mac that have the branch open."""
    blocks = (git(top, "worktree", "list", "--porcelain") or "").split("\n\n")
    return [p for b in blocks if f"branch refs/heads/{branch}" in b.splitlines() if (p := Path(b.splitlines()[0].removeprefix("worktree "))).is_dir()]


def rebasing(top, branch):
    """The folders where a rebase of the branch stopped. git shows such a folder as detached."""
    found = []
    for b in (git(top, "worktree", "list", "--porcelain") or "").split("\n\n"):
        lines = b.splitlines()
        if "detached" not in lines or not (path := Path(lines[0].removeprefix("worktree "))).is_dir():
            continue
        own = Path((git(path, "rev-parse", "--absolute-git-dir") or "").strip())
        if any((f := own / d / "head-name").is_file() and f.read_text().strip() == f"refs/heads/{branch}" for d in ("rebase-merge", "rebase-apply")):
            found.append(path)
    return found


def in_use(top, branch):
    """Why somebody can work on the branch now, in words for the owner, or "". A folder with no change of its own does not count: a work chat leaves one behind."""
    if git(top, "rev-list", "-n", "1", f"refs/remotes/origin/{branch}..refs/heads/{branch}"):
        return f"the branch {branch} on this Mac has commits that are not on GitHub. Push them or remove them"
    if stopped := rebasing(top, branch):
        return f"{stopped[0]} has a rebase of this branch that is not complete. Complete it and push, or stop it"
    for folder in folders(top, branch):
        if git(folder, "status", "--porcelain") != "":
            return f"{folder} has changes of this branch that are not committed. Commit and push them, or remove them"
    return ""


def follow(top, branch, folder):
    """Move the folder of a work chat to the new commit, so that its next push works. Its changes would stop this, and the main folder never moves."""
    run("git", "fetch", "-q", "origin", branch, cwd=top, check=False)
    for path in folders(top, branch):
        if path.parent == folder.parent and git(path, "status", "--porcelain") == "":
            run("git", "merge", "-q", "--ff-only", f"origin/{branch}", cwd=path, check=False)


def data_block(name, text):
    """A text of others cannot end its block or make one of the owner."""
    return block(name, text.replace("<", "&lt;").replace(">", "&gt;"))


def ask_agent(mode, folder, run_dir, prompt):
    """The JSON of the agent. prompt(out): its first message. It prints what the agent cost."""
    state = State(run_dir / "state.json")
    agents = Agents(folder, run_dir, state, lambda: False, lambda text: print(text, flush=True))
    try:
        return agents.run(mode, mode, prompt)
    except End as e:
        if "full" in agents.last:  # from the numbers of the session: a text of an agent can say the same words
            e.more["limit"] = usage_stop.again(e.reason)
        raise
    finally:
        usd = round(sum(s.get("usd") or 0 for s in state.get("sessions", [])), 2)
        print(f"cost: ${usd:.2f}", flush=True)


def push(top, folder, branch, head):
    """A normal push of the new commit of `folder`. head: the commit of the PR before it. git refuses the push when the branch changed."""
    try:
        with drafts.pushing(top, common_dir(top), branch, run("git", "rev-parse", "HEAD", cwd=folder), merged_into=head):
            run("git", "push", "-q", "origin", f"HEAD:refs/heads/{branch}", cwd=folder)
    except Stop as e:
        raise End(FAILED, f"GitHub did not take the result: {e}") from e


def comment(top, number, done, changed, code, data):
    """Say on the PR what the agent did. It has no mark of shipit, so automerge.py also sees a reason for the owner."""
    how = {str(f.get("file")): str(f.get("how") or "") for f in data.get("files") or [] if isinstance(f, dict)}
    rows = [f"- `{f}`{' (code)' if f in code else ''}{': ' + how[f] if how.get(f) else ''}" for f in changed]
    checks = [f"- {c}" for c in data.get("checks") or []]
    text = "\n".join([f"shipit home {done}. **No reviewer read the result.**", "", "Files that changed for this:", *rows, "", "Checks that the agent ran:", *(checks or ["- none"])])
    run("gh", "pr", "comment", str(number), "--body", text.replace("@", "@\u200b"), cwd=top, check=False)  # the sign after @: GitHub then tells nobody


def main(number, kind, correct, after=lambda state, end, reason: None):
    """One correction of one PR. correct(top, common, number, state) ends with End. after: notes more in the state at the end."""
    top = Path(run("git", "rev-parse", "--show-toplevel"))
    common = common_dir(top)
    file = state_file(common, number, kind)
    run_lock.take(file.with_suffix(".lock"), lambda other: f"An agent already corrects PR {number}", folder=str(top))
    state = State(file)
    state.save(state=WORKS, pid=os.getpid(), at=int(time.time()), text="", options=[])
    try:
        correct(top, common, number, state)
    except End as e:
        end, more = e.state if e.state in (CORRECTED, QUESTION, WAITS) else FAILED, e.more
        after(state, end, e.reason)
        state.save(state=end, text=e.reason, options=more.get("options", []))
    except Exception as e:  # each other error is for the owner too: a state `works` would hide the PR
        reason = str(e) if isinstance(e, Stop) else f"{type(e).__name__}: {e}"
        after(state, FAILED, reason)
        state.save(state=FAILED, text=reason)
    print(f"PR {number}: {state['state']}: {state['text']}")


def cli(doc, work):
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        sys.exit(doc)
    try:
        work(sys.argv[1])
    except Stop as e:
        sys.exit(str(e))
