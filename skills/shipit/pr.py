#!/usr/bin/env python3
"""Opens a PR and takes it to its end with no model call between the steps. Run it in the folder of the branch.

    pr.py open <title> <text.md> [--merge]   push the branch, open its PR (or use the open one), and wait for the checks.
                                             --merge: then merge it. Give it only when the owner asked for the merge
    pr.py merged                             the owner merged the PR: update the local main and delete the local branch

It stops at the first problem and changes nothing after it: a failed check, no check, a conflict with main, or changes with no commit.
It prints one line for each step. The last line starts with `done:` or `stopped:`, and exit code 1 means stopped.
It does not merge a PR that is on hold (holds.py).
It never uses a force push or `--admin`. An agent that shipit started cannot use it.
"""

import json
import os
import sys
import time
from pathlib import Path

import checks
import holds
from shell import Stop, run, stop
from worktrees import drop_merged

OFF = "irs-owner-merges"
FIELDS = "number,url,state,mergeable,headRefOid"
TIMEOUT = 1200  # seconds for the checks


def default_branch():
    return run("git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD", check=False).removeprefix("origin/") or "main"


def own_branch(main):
    branch = run("git", "branch", "--show-current")
    if branch in ("", main):
        stop(f"this folder is on {branch or 'no branch'}. Go to the branch of the PR")
    return branch


def view(number):
    return json.loads(run("gh", "pr", "view", str(number), "--json", FIELDS))


def settled(number, sha):
    """The PR when GitHub knows the pushed commit and knows if it has a conflict."""
    for _ in range(10):
        pr = view(number)
        if pr["headRefOid"] == sha and pr["mergeable"] != "UNKNOWN":
            break
        time.sleep(3)
    if pr["headRefOid"] != sha:
        stop(f"GitHub does not show the commit {sha[:7]} in the PR")
    if pr["mergeable"] == "CONFLICTING":
        stop("the PR has a conflict with main, so GitHub starts no checks. Merge main into the branch, then run this again")
    return pr


def pass_checks(number):
    state, failed = checks.wait_checks(number, timeout=TIMEOUT)
    if state != "pass":
        stop(checks.line(state, failed, TIMEOUT))


def update_main(main, branch):
    """Bring the local main to origin/main, and delete the local branch when its work is merged."""
    top = Path(run("git", "worktree", "list", "--porcelain").splitlines()[0].removeprefix("worktree "))
    run("git", "fetch", "-q", "--prune", "origin", cwd=top)
    if run("git", "branch", "--show-current", cwd=top) == main:
        run("git", "merge", "-q", "--ff-only", f"origin/{main}", cwd=top)  # git refuses it when it would write over a change
    else:
        run("git", "fetch", "-q", "origin", f"{main}:{main}", cwd=top)
    print(f"{main}: {run('git', 'log', '-1', '--format=%h %s', main, cwd=top)}")
    drop_merged(branch, top)
    if run("git", "branch", "--list", branch, cwd=top):
        print(f"the local branch {branch} stays: a folder uses it, or it has work that is not merged")


def open_pr(title, text, merge):
    main = default_branch()
    branch = own_branch(main)
    if not Path(text).is_file():
        stop(f"no file {text}")
    if run("git", "status", "--porcelain", "--untracked-files=no"):
        stop("some changes have no commit, so the PR would not have them")
    sha = run("git", "rev-parse", "HEAD")
    run("git", "push", "-q", "-u", "origin", branch)
    print(f"pushed: {branch} {sha[:7]}")
    found = json.loads(run("gh", "pr", "list", "--state", "open", "--head", branch, "--json", "number"))
    number = found[0]["number"] if found else run("gh", "pr", "create", "--base", main, "--head", branch, "--title", title, "--body-file", text).rsplit("/", 1)[-1]
    pr = settled(number, sha)
    print(f"PR: {pr['url']}{' (it was open: its title and text stay)' if found else ''}")
    pass_checks(number)
    if merge:
        time.sleep(checks.INTERVAL)  # a workflow can start later than the others
        pass_checks(number)
    print("checks: pass")
    if not merge:
        return f"{pr['url']} waits for the owner"
    common = Path(run("git", "rev-parse", "--git-common-dir"))
    if (common / OFF).exists():
        stop(f"the owner merges in this repo (.git/{OFF})")
    if hold := holds.find(common, number=number, branch=branch):  # after the checks: a hold can come in that time
        stop(f"the PR is {holds.said(hold)}")
    run("gh", "pr", "merge", str(number), "--squash", "--match-head-commit", sha)
    if view(number)["state"] != "MERGED":
        stop("GitHub did not merge the PR yet")
    print(f"merged: #{number}")
    update_main(main, branch)
    return "merged"


def merged():
    main = default_branch()
    branch = own_branch(main)
    found = json.loads(run("gh", "pr", "list", "--state", "merged", "--head", branch, "--json", "number,headRefOid"))
    if not any(p["headRefOid"] == run("git", "rev-parse", "HEAD") for p in found):
        stop(f"GitHub shows no merged PR with the newest commit of {branch}")
    update_main(main, branch)
    return "main is up to date"


def start(words):
    merge = "--merge" in words
    words = [w for w in words if w != "--merge"]
    if words != ["merged"] and (len(words) != 3 or words[0] != "open"):
        print(__doc__)
        return 2
    try:
        if os.environ.get("IRS_ROLE"):
            stop("an agent of shipit does not open or merge a PR")
        print(f"done: {merged() if words == ['merged'] else open_pr(*words[1:], merge)}")
        return 0
    except Stop as e:
        print(f"stopped: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(start(sys.argv[1:]))
