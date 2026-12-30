"""The draft state of the PRs that shipit made: each one is a draft until the reviews and the checks of its current commit pass.

A PR is managed when it has a record `<common git dir>/shipit/drafts/<number>.json`. shipit never changes the draft state of another PR. The record:
- branch: the branch of the PR.
- approved: the newest commit that shipit pushed with a review.
- due: true until shipit saw the PR ready for that commit. It is one time, so a PR that the owner sets back to draft stays a draft.
- next: the commit that shipit pushes now, when it gets the approval.
"""

import fcntl
import json
import re
import subprocess
from contextlib import contextmanager

import automerge
from checks import runs_on_pr
from run_record import read_json, write_json
from shell import Stop, run

REFUSED = re.compile(r"(?i)draft pull requests are not supported")  # what GitHub says when the plan of the repo has no drafts


def folder(common):
    return common / "shipit" / "drafts"


def record(common, number):
    return read_json(folder(common) / f"{number}.json")


def save(common, number, **change):
    write_json(folder(common) / f"{number}.json", {**(record(common, number) or {}), **change})


@contextmanager
def lock(common, number):
    """One change of the draft state of a PR at a time: the app and a build run in their own processes."""
    folder(common).mkdir(parents=True, exist_ok=True)
    with (folder(common) / f"{number}.lock").open("w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def of_branch(common, branch):
    return [int(f.stem) for f in folder(common).glob("*.json") if (read_json(f) or {}).get("branch") == branch]


def create(top, args, note):
    """Open a PR as a draft. GitHub refuses a draft in this repo -> open a normal PR. args: of `gh pr create`. Return what gh printed."""
    try:
        return run("gh", "pr", "create", *args, "--draft", cwd=top)
    except Stop as e:
        if not REFUSED.search(str(e)):
            raise
        note("GitHub refuses a draft PR in this repo, so the PR is a normal one")
        return run("gh", "pr", "create", *args, cwd=top)


def register(common, number, branch, commit):
    """Make a new PR managed. A record that exists stays: a second approval would undo a draft that the owner set."""
    with lock(common, number):
        if not record(common, number):
            save(common, number, branch=branch, approved=commit, due=True, next="")


def pushed(common, branch, commit):
    """Give the approval to the commit that is on GitHub now."""
    for number in of_branch(common, branch):
        with lock(common, number):
            if record(common, number).get("next") == commit:
                save(common, number, approved=commit, due=True, next="")


@contextmanager
def pushing(top, common, branch, commit, merged_into=None, note=print):
    """Put this around each push. The managed PR of the branch is a draft before the push, and its old approval cannot make it ready.
    merged_into: None when `commit` had a review. Else the push only merges main into that commit, so `commit` is approved when that one was."""
    found, held = None, None
    if of_branch(common, branch):
        prs = json.loads(run("gh", "pr", "list", "--state", "open", "--head", branch, "--json", "number,isDraft,isCrossRepository", cwd=top) or "[]")
        found = next((p for p in prs if not p.get("isCrossRepository") and p["number"] in of_branch(common, branch)), None)
    if found:
        number = found["number"]
        with lock(common, number):
            held = record(common, number)
            save(common, number, due=False, next=commit if merged_into in (None, held["approved"]) else "")
            if not found["isDraft"]:
                try:
                    run("gh", "pr", "ready", str(number), "--undo", cwd=top)
                except Stop as e:
                    if not REFUSED.search(str(e)):
                        save(common, number, due=held["due"])
                        raise
                    note(f"GitHub refuses a draft PR in this repo, so PR {number} stays ready during the push")
    try:
        yield
    except BaseException:
        if held:  # nothing changed on GitHub: a PR that was ready becomes ready again
            with lock(common, found["number"]):
                save(common, found["number"], due=held["due"] or not found["isDraft"], next="")
        raise
    pushed(common, branch, commit)


def passed(top, pr):
    """True when the checks of the head of the PR pass, or the repo has no CI."""
    if pr["statusCheckRollup"]:
        return automerge.ci_state(pr["statusCheckRollup"]) == "pass"
    head = pr["headRefOid"]
    names = automerge.git(top, "ls-tree", "--name-only", head, ".github/workflows/")
    if names is None:
        return False  # git does not have the commit: a doubt is not a pass
    return not any(runs_on_pr(automerge.git(top, "show", f"{head}:{n}") or "on: push") for n in names.splitlines() if n.endswith((".yml", ".yaml")))


def promote(top, common, number):
    """Mark a managed PR ready when its approved commit is its head and the checks pass. Return True when this call did it."""
    if not (record(common, number) or {}).get("due"):
        return False
    with lock(common, number):
        held = record(common, number)
        if not held["due"]:
            return False
        pr = json.loads(run("gh", "pr", "view", str(number), "--json", "state,isDraft,headRefOid,statusCheckRollup", cwd=top))
        if pr["state"] != "OPEN" or pr["headRefOid"] != held["approved"] or pr["isDraft"] and not passed(top, pr):
            return False
        if pr["isDraft"]:
            run("gh", "pr", "ready", str(number), cwd=top)
        save(common, number, due=False)
        return pr["isDraft"]


def promote_all(top, common, prs):
    """promote() for each PR of a list of open PRs, and correct isDraft in the list. A PR that fails now gets the next look."""
    for p in prs:
        try:
            if promote(top, common, p["number"]):
                p["isDraft"] = False
        except (Stop, OSError, ValueError, subprocess.TimeoutExpired) as e:
            print(f"PR {p['number']}: not marked ready: {e}", flush=True)
