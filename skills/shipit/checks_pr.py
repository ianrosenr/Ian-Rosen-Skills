"""Corrects the failed checks of one open PR, and pushes the result. Run it in the main folder of the repo: python3 checks_pr.py <PR number>

The app shipit home starts it (home/failed_checks.py). It works in its own worktree, so the main folder of the owner stays as it is.
Steps: does a check still fail -> is the branch free -> an agent reads the failed log and corrects the cause -> this script checks the result, commits and pushes.
The agent never commits and never pushes. A correction that deletes a test file or changes a workflow is not pushed. Nothing here merges the PR.
`.git/shipit/checks/<PR>.json` says how it ended. `tries` there counts the corrections in a row with no passed checks.
"""

import json
import re
import time

import correction
import drafts
import usage_stop
from agent_input import block, message, project_rules
from automerge import TEXT
from correction import CORRECTED, FAILED, FIELDS, WAITS, comment, data_block, follow, in_use, push
from run_record import End
from shell import run

MODE = "check-fix"
TEST_FILE = re.compile(r"(^|/)(tests?|__tests__)/|(^|/)test_[^/]+$|(_test|\.test|\.spec)\.\w+$")
WORKFLOWS = ".github/workflows/"
JOBS, LOG_END = 4, 15000  # the failed jobs that the agent gets, and the last characters of each log


def logs(top, failed):
    """For each failed check: its name, its link, and the end of the log of its failed steps when GitHub Actions ran it."""
    out = []
    for row in failed[:JOBS]:
        link = row.get("detailsUrl") or row.get("targetUrl") or ""
        job = drafts.JOB.search(link)
        log = run("gh", "run", "view", "--repo", job[1], "--job", job[2], "--log-failed", cwd=top, check=False) if job else ""
        out.append(f"check: {row.get('name') or row.get('context')}\nlink: {link}\n{log[-LOG_END:] or 'no log'}")
    return "\n\n".join(out)


def prompt(folder, pr, failed_log, out):
    """The first message of the agent. The log and the texts of the PR are data (rules/modes/check-fix.md)."""
    return message(*project_rules(folder), data_block("pr", f"{pr['title']}\n\n{(pr['body'] or '')[:20000]}"), data_block("failed checks", failed_log),
                   block("branch", pr["headRefName"]), base=run("git", "merge-base", "HEAD", "origin/main", cwd=folder), out=out)


def refused(folder):
    """(each changed file, why shipit does not push them or "")."""
    parts = run("git", "diff", "--cached", "--no-renames", "--name-status", "-z", cwd=folder).split("\0")
    rows = list(zip(parts[::2], parts[1::2]))
    if gone := [f for mark, f in rows if mark == "D" and TEST_FILE.search(f)]:
        return [f for _, f in rows], f"the correction deletes the test file {', '.join(gone)}, so shipit did not push it"
    if flows := [f for _, f in rows if f.startswith(WORKFLOWS)]:
        return [f for _, f in rows], f"the correction changes {', '.join(flows)}, so shipit did not push it. Only you change a workflow"
    return [f for _, f in rows], ""


def correct(top, common, number, state):
    pr = json.loads(run("gh", "pr", "view", str(number), "--json", f"{FIELDS},statusCheckRollup", cwd=top))
    if pr["state"] != "OPEN" or pr["isCrossRepository"] or pr["baseRefName"] != "main":
        raise End(FAILED, "it is not an open PR to main from a branch of this repo")
    branch, folder = pr["headRefName"], top.parent / f"{top.name}-worktrees" / f"checks-{number}"
    run("git", "fetch", "-q", "origin", cwd=top)
    head = run("git", "rev-parse", f"refs/remotes/origin/{branch}", cwd=top)
    if head != pr["headRefOid"]:
        raise End(WAITS, "GitHub does not show the newest commit of the branch yet")
    failed, _, _ = drafts.failures(top, pr["statusCheckRollup"])
    if not failed:
        raise End(WAITS, "no check fails any more")
    if reason := in_use(top, branch):
        raise End(WAITS, reason)
    state.save(head=head)  # from here on, this commit is tried
    run_dir = state.path.parent / f"{number}-{time.time_ns()}"
    run_dir.mkdir()
    run("git", "worktree", "add", "-q", "--detach", str(folder), head, cwd=top)
    try:
        data = correction.ask_agent(MODE, folder, run_dir, lambda out: prompt(folder, pr, logs(top, failed), out))
        if data["status"] != "done":
            raise End(FAILED, str(data.get("problem") or "the agent could not correct the failed check"))
        if run("git", "rev-parse", "HEAD", cwd=folder) != head:
            raise End(FAILED, "the agent made a commit itself, so shipit does not push its work")
        run("git", "add", "-u", ":/", cwd=folder)  # not -A: a test run can leave new files. The agent adds a new file itself
        changed, why = refused(folder)
        if not changed:
            raise End(FAILED, str(data.get("problem") or "the agent changed no file, so only you can correct this check"))
        if why:
            raise End(FAILED, why)
        run("git", "commit", "-q", "-m", f"Correct the failed checks of {branch}", "-m", f"shipit changed {', '.join(changed)}. No reviewer read the result.", cwd=folder)
        if reason := in_use(top, branch):
            raise End(WAITS, reason)
        push(top, folder, branch, head)
    finally:
        run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)
    code = [f for f in changed if not TEXT.search(f)]
    state.save(files=sorted({*state.get("files", []), *changed}), code=sorted({*state.get("code", []), *code}))  # of each correction of this PR
    comment(top, number, "corrected a failed check of this PR", changed, code, data)
    follow(top, branch, folder)
    raise End(CORRECTED, f"an agent corrected {', '.join(changed)}")


def count(state, end, reason):
    """A try is a correction that came to an end. A wait and a usage limit are none."""
    if end != WAITS and not usage_stop.again(reason):
        state.save(tries=state.get("tries", 0) + 1)


def main(number):
    correction.main(number, "checks", correct, count)


if __name__ == "__main__":
    correction.cli(__doc__, main)
