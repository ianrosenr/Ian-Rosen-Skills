"""Corrects the conflict of one open PR with main, and pushes the result. Run it in the main folder of the repo: python3 conflict_pr.py <PR number>

The app shipit home starts it (home/conflicts.py). It works in its own worktree, so the main folder of the owner stays as it is.
Steps: is the branch free -> try the merge with no agent -> a script corrects the clear conflicts (simple_conflicts.py) -> an agent corrects the other files -> this script checks the result, commits and pushes.
The agent never commits and never pushes. The push is a normal one: git refuses it when the branch changed in the meantime. Nothing here merges the PR.
`.git/shipit/conflicts/<PR>.json` says how it ended. The app reads it, and writes the answers of the owner there.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import drafts
import run_lock
import simple_conflicts
import stored_check
from agent_input import block, message, project_rules
from agents import Agents
from automerge import TEXT
from run_record import End, State
from shell import Stop, common_dir, run
from worktrees import solve_plan, update_branch

WORKS = "works"
CORRECTED = "corrected"  # the branch has main in it, and it is on GitHub
QUESTION = "question"  # only the owner can decide. The branch did not change
FAILED = "failed"  # the branch did not change
WAITS = "waits"  # another agent or the owner uses the branch: no agent started, so a later look tries again
MODE = "conflict"
FIELDS = "number,title,body,url,state,headRefName,headRefOid,baseRefName,isCrossRepository"
MARKS = (b"<<<<<<< ", b">>>>>>> ")


def state_file(common, number):
    return common / "shipit" / "conflicts" / f"{number}.json"


def git(cwd, *args):
    """The output of a git command, or None when it fails."""
    r = subprocess.run(["git", *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    return r.stdout.decode(errors="replace") if r.returncode == 0 else None


def automatic(cwd, head, main):
    """(the tree of a merge that nobody corrected, its conflicts as `<mode> <blob> <step>\\t<path>`). The same conflicts need the same correction."""
    r = subprocess.run(["git", "merge-tree", "--write-tree", "--no-messages", "-z", head, main], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    if r.returncode not in (0, 1):
        raise Stop(f"git cannot compare the branch with main: {r.stderr.decode(errors='replace').strip()[-300:]}")
    tree, *rows = r.stdout.decode(errors="replace").strip("\0").split("\0")
    return tree, sorted(rows)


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


def prompt(folder, pr, main, files, answers, out):
    """The first message of the agent. The texts of the PR are data (rules/modes/conflict.md)."""
    start = run("git", "merge-base", "HEAD", main, cwd=folder)
    log = lambda ref: run("git", "log", "--no-merges", "-n", "30", "--format=%h %s", f"{start}..{ref}", "--", *(f":(top){f}" for f in files), cwd=folder)  # noqa: E731
    data = lambda name, text: block(name, text.replace("<", "&lt;").replace(">", "&gt;"))  # noqa: E731  a text of others cannot end its block or make one of the owner
    return message(*project_rules(folder), data("pr", f"{pr['title']}\n\n{(pr['body'] or '')[:20000]}"), data("commits of the PR in these files", log("HEAD")), data("commits of main in these files", log(main)),
                   *([block("files with the full check of the PR", "\n".join(checked))] if (checked := stored_check.paths(common_dir(folder), pr.get("number"))) else []),
                   *([block("answers of the owner", "\n\n".join(f"Question: {a['question']}\nAnswer: {a['answer']}" for a in answers))] if answers else []),
                   data("files with a conflict", "\n".join(files)), start=start, out=out)


def ask_agent(folder, run_dir, pr, main, files, answers):
    """What the agent says. A question, a problem or a wrong answer ends the run."""
    state = State(run_dir / "state.json")
    try:
        data = Agents(folder, run_dir, state, lambda: False, lambda text: print(text, flush=True)).run(MODE, MODE, lambda out: prompt(folder, pr, main, files, answers, out))
    finally:
        usd = round(sum(s.get("usd") or 0 for s in state.get("sessions", [])), 2)
        print(f"cost: ${usd:.2f}", flush=True)
    if data["status"] == "question":
        q = data.get("question")
        options = q.get("options") if isinstance(q, dict) else None
        if not options or not q.get("text") or not all(isinstance(o, dict) and o.get("label") for o in options):
            raise End(FAILED, "the agent needs a decision, but it gave no clear question")
        raise End(QUESTION, str(q["text"]), options=[{"label": str(o["label"]), "description": str(o.get("description") or "")} for o in options])
    if data["status"] != "done":
        raise End(FAILED, str(data.get("problem") or "the agent could not correct the conflict"))
    return data


def commit(folder, branch, head, main, files):
    """Commit the work of the agent as the merge of main. It must be only that merge."""
    if run("git", "rev-parse", "HEAD", cwd=folder) != head or (git(folder, "rev-parse", "-q", "--verify", "MERGE_HEAD") or "").strip() != main:
        raise End(FAILED, "the agent changed the merge itself, so shipit does not push its work")
    left = [f for f in files if (folder / f).is_file() and any(line.startswith(MARKS) for line in (folder / f).read_bytes().splitlines())]
    if left:
        raise End(FAILED, f"the agent left the marks of the conflict in {', '.join(left)}")
    run("git", "add", "-u", ":/", cwd=folder)  # not -A: a test run can leave new files. The agent adds a new file itself
    run("git", "commit", "-q", "-m", f"Merge main into {branch}", "-m", f"shipit corrected the conflict in {', '.join(files)}. No reviewer read the result.", cwd=folder)


def comment(top, number, changed, code, data):
    """Say on the PR what the agent did. It has no mark of shipit, so automerge.py also sees a reason for the owner."""
    how = {str(f.get("file")): str(f.get("how") or "") for f in data.get("files") or [] if isinstance(f, dict)}
    rows = [f"- `{f}`{' (code)' if f in code else ''}{': ' + how[f] if how.get(f) else ''}" for f in changed]
    checks = [f"- {c}" for c in data.get("checks") or []]
    text = "\n".join(["shipit home merged main into this branch and corrected the conflict. **No reviewer read the result.**", "", "Files that changed for this:", *rows, "", "Checks that the agent ran:", *(checks or ["- none"])])
    run("gh", "pr", "comment", str(number), "--body", text.replace("@", "@\u200b"), cwd=top, check=False)  # the sign after @: GitHub then tells nobody


def follow(top, branch, folder):
    """Move the folder of a work chat to the new commit, so that its next push works. Its changes would stop this, and the main folder never moves."""
    run("git", "fetch", "-q", "origin", branch, cwd=top, check=False)
    for path in folders(top, branch):
        if path.parent == folder.parent and git(path, "status", "--porcelain") == "":
            run("git", "merge", "-q", "--ff-only", f"origin/{branch}", cwd=path, check=False)


def correct(top, common, number, state):
    pr = json.loads(run("gh", "pr", "view", str(number), "--json", FIELDS, cwd=top))
    if pr["state"] != "OPEN" or pr["isCrossRepository"] or pr["baseRefName"] != "main":
        raise End(FAILED, "it is not an open PR to main from a branch of this repo")
    branch, folder = pr["headRefName"], top.parent / f"{top.name}-worktrees" / f"conflict-{number}"
    run("git", "fetch", "-q", "origin", cwd=top)
    head, main = (run("git", "rev-parse", f"refs/remotes/origin/{b}", cwd=top) for b in (branch, "main"))
    if reason := in_use(top, branch):
        raise End(WAITS, reason)
    tree, same = automatic(top, head, main)
    state.save(head=head, main=main, same=same)  # from here on, this pair of commits is tried
    problem = update_branch(top, folder, branch)
    if not problem:
        follow(top, branch, folder)
        raise End(CORRECTED, "git merged main with no agent")
    if not same:
        raise End(FAILED, problem)
    run("git", "worktree", "add", "-q", "--detach", str(folder), head, cwd=top)
    try:
        run("git", "merge", "-q", "--no-commit", main, cwd=folder, check=False)
        files = [f for f in run("git", "diff", "--name-only", "--diff-filter=U", "-z", cwd=folder).split("\0") if f and not (f == "plan.md" and solve_plan(folder))]
        solved, data = simple_conflicts.solve(folder, files), {}
        if left := [f for f in files if f not in solved]:
            run_dir = state.path.parent / f"{number}-{time.time_ns()}"
            run_dir.mkdir()
            data = ask_agent(folder, run_dir, pr, main, left, state.get("answers", []))
        data["files"] = [*({"file": f, "how": how} for f, how in solved.items()), *(data.get("files") or [])]
        commit(folder, branch, head, main, files)
        # also each file with a conflict: the agent can keep what the tree of the automatic merge has, and so drop a deletion
        changed = sorted({*files, *(f for f in run("git", "diff", "--no-renames", "--name-only", "-z", tree, "HEAD", cwd=folder).split("\0") if f)})
        code = [f for f in changed if not TEXT.search(f)]
        if reason := in_use(top, branch):
            raise End(WAITS, reason)
        try:
            with drafts.pushing(top, common_dir(top), branch, run("git", "rev-parse", "HEAD", cwd=folder), merged_into=head):
                run("git", "push", "-q", "origin", f"HEAD:refs/heads/{branch}", cwd=folder)
        except Stop as e:
            raise End(FAILED, f"GitHub did not take the result: {e}") from e
    finally:
        run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)
    state.save(files=sorted({*state.get("files", []), *changed}), code=sorted({*state.get("code", []), *code}))  # of each correction of this PR
    comment(top, number, changed, code, data)
    follow(top, branch, folder)
    raise End(CORRECTED, f"{'an agent' if left else 'a script'} corrected {', '.join(changed)}")


def main(number):
    top = Path(run("git", "rev-parse", "--show-toplevel"))
    common = common_dir(top)
    file = state_file(common, number)
    run_lock.take(file.with_suffix(".lock"), lambda other: f"An agent already corrects PR {number}", folder=str(top))
    state = State(file)
    state.save(state=WORKS, pid=os.getpid(), at=int(time.time()), text="", options=[])
    try:
        correct(top, common, number, state)
    except End as e:
        end, more = e.state if e.state in (CORRECTED, QUESTION, WAITS) else FAILED, e.more
        state.save(state=end, text=e.reason, options=more.get("options", []))
    except Exception as e:  # each other error is for the owner too: a state `works` would hide the PR
        state.save(state=FAILED, text=str(e) if isinstance(e, Stop) else f"{type(e).__name__}: {e}")
    print(f"PR {number}: {state['state']}: {state['text']}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        sys.exit(__doc__)
    try:
        main(sys.argv[1])
    except Stop as e:
        sys.exit(str(e))
