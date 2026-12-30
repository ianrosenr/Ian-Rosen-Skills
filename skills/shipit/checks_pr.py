"""Corrects the failed checks of one open PR, and pushes the result. Run it in the main folder of the repo: python3 checks_pr.py <PR number>

The app shipit home starts it (home/failed_checks.py). It works in its own worktree, so the main folder of the owner stays as it is.
Steps: does a check still fail -> is the branch free -> an agent reads the failed log and corrects the cause -> this script checks the result, commits and pushes.
The agent never commits and never pushes. Nothing here merges the PR.
A correction is not pushed when it deletes or empties a test file, adds a skip to one, or changes the settings of the tests.
It is also not pushed when it changes a file of CI or of a deploy, the rules or permissions of the agents, or a file that can set how the tests run.
`.git/shipit/checks/<PR>.json` says how it ended. `tries` there counts the corrections in a row with no passed checks.
`unreviewed` there says that a correction went to the PR. plan_pr.py then leaves the merge to the owner.
"""

import json
import re
import time
from fnmatch import fnmatchcase
from pathlib import Path

import correction
import drafts
from agent_input import block, message, project_rules
from automerge import PATHS, TEXT
from correction import CORRECTED, FAILED, FIELDS, WAITS, comment, data_block, follow, in_use, push
from run_record import End
from shell import run

MODE = "check-fix"
TEST_FILE = re.compile(r"(?i:(^|/)(tests?|__tests__|specs?|e2e|cypress)/|(^|/)test_[^/]+$|(^|/)conftest\.py$|[_.](test|spec|cy|e2e)\.\w+$)"
                       r"|[a-z0-9]Tests?\.(java|kt|swift|cs|php|scala|m)$")  # FooTest.java, but not latest.java
SKIP = re.compile(r"mark\.(skip|skipif|xfail)\b|unittest\.skip|\bskipTest\(|\bSkipTest\b|@skip(If|Unless)?\(|pytest\.(skip|xfail)\(|\b(it|test|describe)\.(skip|only)\b|\b(xit|xdescribe)\(|\bt\.Skip(Now|f)?\(|@Disabled\b|@Ignore\b|XCTSkip")
WORKFLOWS = ".github/workflows/"
# they hold the test command or the settings of a test runner
TEST_RUNNERS = ["*pyproject.toml", "*package.json", "*jest.config.*", "*vitest.config.*", "*vitest.workspace.*", "*vite.config.*", "*playwright.config.*", "*cypress.config.*", "*karma.conf.*", "*.mocharc*"]
JOBS, LOG_END = 4, 15000  # the failed jobs that the agent gets, and the last characters of each log


def logs(top, failed, repo):
    """For each failed check: its name, its link, and the end of the log of its failed steps when GitHub Actions of `repo` ran it."""
    out = []
    for row in failed[:JOBS]:
        link = row.get("detailsUrl") or row.get("targetUrl") or ""
        job = drafts.JOB.search(link)
        log = ""
        if job and job[1].lower() == repo.lower():  # a log of another repo can hold each text. `run view` gives no log while another job of the run works. The API gives the log of one ended job
            api = ("gh", "api", f"repos/{job[1]}/actions/jobs/{job[2]}/logs")
            # A new gh gives a colored log only with the flag. An old gh does not know the flag
            log = (run("gh", "run", "view", "--repo", job[1], "--job", job[2], "--log-failed", cwd=top, check=False)
                   or run(*api, "--allow-escape-sequences", cwd=top, check=False) or run(*api, cwd=top, check=False))
        out.append(f"check: {row.get('name') or row.get('context')}\nlink: {link}\n{log[-LOG_END:] or 'no log'}")
    return "\n\n".join(out)


def prompt(folder, pr, failed_log, out):
    """The first message of the agent. The log and the texts of the PR are data (rules/modes/check-fix.md)."""
    return message(*project_rules(folder), data_block("pr", f"{pr['title']}\n\n{(pr['body'] or '')[:20000]}"), data_block("failed checks", failed_log),
                   block("branch", pr["headRefName"]), base=run("git", "merge-base", "HEAD", "origin/main", cwd=folder), out=out)


def weakened(folder, file):
    """True when the staged change of a test file leaves it empty, or adds a line that skips tests."""
    patch = run("git", "diff", "--cached", "--no-ext-diff", "--no-renames", "-U0", "--", f":/{file}", cwd=folder).splitlines()
    added = [x[1:] for x in patch if x.startswith("+") and not x.startswith("+++ ")]
    emptied = any(x.startswith("-") for x in patch) and not run("git", "show", f":{file}", cwd=folder)
    return emptied or any(SKIP.search(x) for x in added)


def refused(folder):
    """(each changed file, why shipit does not push them or "")."""
    parts = run("git", "diff", "--cached", "--no-renames", "--name-status", "-z", cwd=folder).split("\0")
    rows = list(zip(parts[::2], parts[1::2]))
    if gone := [f for mark, f in rows if mark == "D" and TEST_FILE.search(f)]:
        return [f for _, f in rows], f"the correction deletes the test file {', '.join(gone)}, so shipit did not push it"
    if weak := [f for mark, f in rows if mark != "D" and TEST_FILE.search(f) and weakened(folder, f)]:
        return [f for _, f in rows], f"the correction empties or skips tests in {', '.join(weak)}, so shipit did not push it"
    if flows := [f for _, f in rows if f.startswith(WORKFLOWS)]:
        return [f for _, f in rows], f"the correction changes {', '.join(flows)}, so shipit did not push it. Only you change a workflow"
    for globs, whose in ((PATHS["agent permissions"], "the rules of the agents"), ((".github/*", *PATHS["deploy or CI"]), "a file of CI or of a deploy"),
                         ([*PATHS["test settings"], *TEST_RUNNERS], "the settings of the tests")):
        if held := [f for _, f in rows if Path(f).name != "README.md" and any(fnmatchcase(f.lower(), g.lower()) for g in globs)]:
            return [f for _, f in rows], f"the correction changes {', '.join(held)}, so shipit did not push it. Only you change {whose}"
    return [f for _, f in rows], ""


def correct(top, common, number, state):
    state.save(agent=False, head="", limit=0)  # an error before the agent is no try, and a later read starts again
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
    run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)  # of a correction that was killed
    run("git", "worktree", "add", "-q", "--detach", str(folder), head, cwd=top)
    try:
        state.save(agent=True)
        try:
            data = correction.ask_agent(MODE, folder, run_dir, lambda out: prompt(folder, pr, logs(top, failed, "/".join(pr["url"].split("/")[3:5])), out))
        except End as e:
            state.save(limit=e.more.get("limit", 0))  # only a usage limit of the provider sets it
            raise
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
        state.save(unreviewed=True)  # before the push, so that no merge can come first
        push(top, folder, branch, head)
        state.save(pushed=int(time.time()))
    finally:
        run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)
    code = [f for f in changed if not TEXT.search(f)]
    state.save(files=sorted({*state.get("files", []), *changed}), code=sorted({*state.get("code", []), *code}))  # of each correction of this PR
    comment(top, number, "corrected a failed check of this PR", changed, code, data)
    follow(top, branch, folder)
    raise End(CORRECTED, f"an agent corrected {', '.join(changed)}")


def count(state, end, reason):
    """A try is a correction that came to an end. A wait and a usage limit are none."""
    if state.get("agent") and end != WAITS and not state.get("limit"):
        state.save(tries=state.get("tries", 0) + 1)


def main(number):
    correction.main(number, "checks", correct, count)


if __name__ == "__main__":
    correction.cli(__doc__, main)
