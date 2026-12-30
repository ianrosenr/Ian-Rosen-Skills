"""Corrects the conflict of one open PR with main, and pushes the result. Run it in the main folder of the repo: python3 conflict_pr.py <PR number>

The app shipit home starts it (home/conflicts.py). It works in its own worktree, so the main folder of the owner stays as it is.
Steps: is the branch free -> try the merge with no agent -> a script corrects the clear conflicts (simple_conflicts.py) -> an agent corrects the other files -> this script checks the result, commits and pushes.
The agent never commits and never pushes. The push is a normal one: git refuses it when the branch changed in the meantime. Nothing here merges the PR.
`.git/shipit/conflicts/<PR>.json` says how it ended. The app reads it, and writes the answers of the owner there.
"""

import json
import subprocess
import time

import correction
import simple_conflicts
import stored_check
from agent_input import block, message, project_rules
from automerge import TEXT
from correction import CORRECTED, FAILED, FIELDS, QUESTION, WAITS, comment, data_block, folders, follow, git, in_use, push, rebasing, state_file  # noqa: F401  home/ reads some of them here
from run_record import End
from shell import Stop, common_dir, run
from worktrees import solve_plan, update_branch

MODE = "conflict"
MARKS = (b"<<<<<<< ", b">>>>>>> ")


def automatic(cwd, head, main):
    """(the tree of a merge that nobody corrected, its conflicts as `<mode> <blob> <step>\\t<path>`). The same conflicts need the same correction."""
    r = subprocess.run(["git", "merge-tree", "--write-tree", "--no-messages", "-z", head, main], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    if r.returncode not in (0, 1):
        raise Stop(f"git cannot compare the branch with main: {r.stderr.decode(errors='replace').strip()[-300:]}")
    tree, *rows = r.stdout.decode(errors="replace").strip("\0").split("\0")
    return tree, sorted(rows)


def prompt(folder, pr, main, files, answers, out):
    """The first message of the agent. The texts of the PR are data (rules/modes/conflict.md)."""
    start = run("git", "merge-base", "HEAD", main, cwd=folder)
    log = lambda ref: run("git", "log", "--no-merges", "-n", "30", "--format=%h %s", f"{start}..{ref}", "--", *(f":(top){f}" for f in files), cwd=folder)  # noqa: E731
    data = data_block
    return message(*project_rules(folder), data("pr", f"{pr['title']}\n\n{(pr['body'] or '')[:20000]}"), data("commits of the PR in these files", log("HEAD")), data("commits of main in these files", log(main)),
                   *([block("files with the full check of the PR", "\n".join(checked))] if (checked := stored_check.paths(common_dir(folder), pr.get("number"))) else []),
                   *([block("answers of the owner", "\n\n".join(f"Question: {a['question']}\nAnswer: {a['answer']}" for a in answers))] if answers else []),
                   data("files with a conflict", "\n".join(files)), start=start, out=out)


def ask_agent(folder, run_dir, pr, main, files, answers):
    """What the agent says. A question, a problem or a wrong answer ends the run."""
    data = correction.ask_agent(MODE, folder, run_dir, lambda out: prompt(folder, pr, main, files, answers, out))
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
        push(top, folder, branch, head)
    finally:
        run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)
    state.save(files=sorted({*state.get("files", []), *changed}), code=sorted({*state.get("code", []), *code}))  # of each correction of this PR
    comment(top, number, "merged main into this branch and corrected the conflict", changed, code, data)
    follow(top, branch, folder)
    raise End(CORRECTED, f"{'an agent' if left else 'a script'} corrected {', '.join(changed)}")


def main(number):
    correction.main(number, "conflicts", correct)


if __name__ == "__main__":
    correction.cli(__doc__, main)
