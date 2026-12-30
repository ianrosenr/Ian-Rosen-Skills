"""The draft state of the PRs that shipit made: each one is a draft until the reviews and the checks of its current commit pass.

A PR is managed when it has a record `<common git dir>/shipit/drafts/<number>.json`. shipit never changes the draft state of another PR. The record:
- branch: the branch of the PR.
- approved: the newest commit that shipit pushed with a review.
- due: true until shipit saw the PR ready for that commit. It is one time, so a PR that the owner sets back to draft stays a draft.
- next: the commit that shipit pushes, when it gets the approval. It stays until GitHub has that commit, also when the run stopped.
- hold: the owner set the PR back to draft, and the push of `next` only merges main. That push gives no new permission to mark it ready.
- ready: true when shipit saw the PR ready, false after a push of shipit. A draft with true, due false and no `next`: the owner set it back. A record from before this key counts as true.
- back: shipit saw that the owner set the PR back to draft. It gives no reason for this draft. New work of shipit ends it.
- seen: [head, time] when shipit home first saw the draft with this head. After NO_CHECKS_AFTER, no check is a problem.
- failed: [head, error] when `gh pr ready` failed for this head.

A draft gate is a failed job that only says that a draft runs no tests: its failed step has the name of GATE. It never stops a draft from getting ready.
"""

import fcntl
import json
import re
import subprocess
import time
from contextlib import contextmanager

import automerge
from checks import FAILED, latest, rollup_state, runs_on_pr
from repo_tests import ci_job, of_job
from run_record import read_json, write_json
from shell import Stop, run

NO_CHECKS_AFTER = 600  # seconds that GitHub can take to start the checks of a new head
NO_CHECKS = "GitHub did not start the checks. Open the PR on GitHub, check that GitHub Actions is on for the repo, then close the PR and open it again"
NO_PUSH = "shipit did not finish a push to this PR. Start that work again, or mark the PR ready on GitHub"
UNKNOWN_CHECK = "a check failed, and GitHub does not say why. Open the PR on GitHub, and read the check"
REFUSED = re.compile(r"(?i)draft pull requests are not supported")  # what GitHub says when the plan of the repo has no drafts


GATE = "Draft PR - tests not run"  # the name of the step in a workflow
JOB = re.compile(r"^https://github\.com/([\w.-]+/[\w.-]+)/actions/runs/\d+/job/(\d+)")
_gates = {}  # (folder, job) -> is it a draft gate. A job that ended never changes
_unknown = {}  # (folder, job) -> when GitHub gave no steps
ASK_AGAIN = 60  # seconds. The app looks each few seconds, and GitHub can have a rate limit


def _said(row):
    return str(row.get("conclusion") or row.get("state") or "").upper()


def _ended(row):
    return _said(row) in FAILED | {"SUCCESS", "NEUTRAL", "SKIPPED"}


def is_gate(top, row):
    """True for a draft gate. None: GitHub did not give the steps of the job."""
    if not (job := JOB.search(row.get("detailsUrl") or "")):
        return False
    key = str(top), job[2]
    if key not in _gates:
        if key in _unknown and time.monotonic() - _unknown[key] < ASK_AGAIN:
            return None
        try:
            steps = json.loads(run("gh", "api", "repos/{owner}/{repo}/actions/jobs/" + job[2], cwd=top, check=False))["steps"]
        except (ValueError, KeyError, TypeError):
            _unknown[key] = time.monotonic()
            return None
        failed = [s.get("name") for s in steps if s.get("conclusion") == "failure"]
        _gates[key] = bool(failed) and all(n == GATE for n in failed)
    return _gates[key]


def failures(top, rows):
    """(the failed checks, the draft gates, the failed checks that are not known to be one of the two) of a `statusCheckRollup`."""
    out = {False: [], True: [], None: []}
    for row in latest(rows or []):
        if _said(row) in FAILED:
            out[is_gate(top, row)].append(row)
    return out[False], out[True], out[None]


def checks_end(top, rows):
    """None while a check runs, or when only a draft gate failed. Else the names of the failed checks: [] is a pass."""
    rows = latest(rows or [])
    if not rows or not all(map(_ended, rows)):
        return None
    failed, gates, unknown = failures(top, rows)
    if not failed and (gates or unknown):
        return None
    return [str(r.get("name") or r.get("context")) for r in failed]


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


def on_the_way(held):
    """True while a push of shipit is on the way, or never ended. A PR that shipit saw ready after that push waits for none."""
    return bool(held["next"]) and not held.get("ready")


def arrived(common, number, commit):
    """GitHub has `commit`. It is the one that shipit pushed -> give it the approval. Call it inside lock()."""
    held = record(common, number)
    if held.get("next") == commit:
        save(common, number, approved=commit, due=not held.get("hold"), next="")


def pushed(common, branch, commit):
    """Give the approval to the commit that is on GitHub now."""
    for number in of_branch(common, branch):
        with lock(common, number):
            arrived(common, number, commit)


def same_work(top, held, head):
    """True when `head` is the approved commit, or that commit merged with main and no other change (the button "Update branch" of GitHub)."""
    if head == held["approved"]:
        return True
    run("git", "fetch", "-q", "--no-write-fetch-head", "origin", "main", held["branch"], cwd=top, check=False)  # git may not have a commit of GitHub
    main = automerge.git(top, "merge-base", "origin/main", head)  # the newest main that `head` has: main can move after that merge
    return bool(main) and automerge.same_code(top, held["approved"], head, main.strip())


@contextmanager
def pushing(top, common, branch, commit, merged_into=None, note=print):
    """Put this around each push. The managed PR of the branch is a draft before the push, and its old approval cannot make it ready.
    merged_into: None when `commit` had a review. Else the push only corrects that commit (a merge of main, or a failed check), so `commit` is approved when that one was."""
    found, held = None, None
    if of_branch(common, branch):
        prs = json.loads(run("gh", "pr", "list", "--state", "open", "--head", branch, "--json", "number,isDraft,isCrossRepository", cwd=top) or "[]")
        found = next((p for p in prs if not p.get("isCrossRepository") and p["number"] in of_branch(common, branch)), None)
    if found:
        number = found["number"]
        with lock(common, number):
            held = record(common, number)
            approved = merged_into is None or same_work(top, held, merged_into)
            # A draft with no permission and no push on the way: the owner set it back. A merge of main is no new work.
            hold = merged_into is not None and found["isDraft"] and not held["due"] and bool(held.get("hold") or not on_the_way(held))
            # A merge of main or a correction is not new work
            back = merged_into is not None and found["isDraft"] and bool(held.get("back") or not held["due"] and not on_the_way(held) and held.get("ready", True))
            save(common, number, due=False, next=commit if approved else "", hold=hold, back=back, ready=False, seen=None)
            if not found["isDraft"]:
                try:
                    run("gh", "pr", "ready", str(number), "--undo", cwd=top)
                except Stop as e:
                    if not REFUSED.search(str(e)):
                        save(common, number, **{"ready": True, **held})
                        raise
                    note(f"GitHub refuses a draft PR in this repo, so PR {number} stays ready during the push")
    try:
        yield
    except BaseException:
        if held:  # a PR that was ready becomes ready again. `next` stays: GitHub can have the push, also after a Stop or a lost connection
            with lock(common, found["number"]):
                save(common, found["number"], due=held["due"] or not found["isDraft"])
        raise
    pushed(common, branch, commit)


def tests_passed(rows, job):
    """True when the CI test job ran and each part of it is green. A skipped job ran no test."""
    said = {r.get("name") or "": str(r.get("conclusion") or "").upper() for r in latest(rows)}
    parts = of_job(said, job)
    return bool(parts) and all(said[n] == "SUCCESS" for n in parts)


def passed(top, pr):
    """True when the checks of the head of the PR pass, or the repo has no CI. A draft gate does not count. A repo that names its CI test job needs that job green."""
    rows = pr["statusCheckRollup"]
    if (job := ci_job(top)) and not tests_passed(rows or [], job):
        return False
    if gates := failures(top, rows)[1]:
        rows = [r for r in latest(rows) if r not in gates]
    if (state := rollup_state(rows)) != "none":
        return state == "passed"
    if gates:
        return True  # there is no other check
    head = pr["headRefOid"]
    names = automerge.git(top, "ls-tree", "--name-only", head, ".github/workflows/")
    if names is None:
        return False  # git does not have the commit: a doubt is not a pass
    return not any(runs_on_pr(automerge.git(top, "show", f"{head}:{n}") or "on: push") for n in names.splitlines() if n.endswith((".yml", ".yaml")))


def can_promote(top, common, number, pr):
    """True when shipit can mark this draft ready now. pr: {headRefOid, statusCheckRollup} of `gh pr view`."""
    held = record(common, number)
    return bool(held and held["due"]) and same_work(top, held, pr["headRefOid"]) and passed(top, pr)


def promote(top, common, number, draft=True):
    """Mark a managed PR ready when its head has the approved work and the checks pass. Return True when this call did it.
    draft: False when the caller saw the PR ready. The record keeps that, also when another person marked it."""
    held = record(common, number) or {}
    if not (held.get("due") or held.get("next")) and (draft or held.get("ready", True)):
        return False
    with lock(common, number):
        pr = json.loads(run("gh", "pr", "view", str(number), "--json", "state,isDraft,headRefOid,statusCheckRollup", cwd=top))
        if pr["state"] != "OPEN":
            return False
        arrived(common, number, pr["headRefOid"])  # of a push after which the run stopped
        held = record(common, number)
        if not pr["isDraft"]:
            save(common, number, due=False, ready=True)  # a draft after this is the choice of the owner
        if not held["due"] or not same_work(top, held, pr["headRefOid"]) or pr["isDraft"] and not passed(top, pr):
            return False
        if pr["isDraft"]:
            try:
                run("gh", "pr", "ready", str(number), cwd=top)
            except Stop as e:
                save(common, number, failed=[pr["headRefOid"], str(e).strip().splitlines()[-1][:200]])
                raise
        save(common, number, approved=pr["headRefOid"], due=False, next="", failed=None, ready=True)  # no push is on the way now
        return pr["isDraft"]


def stuck(top, common, pr):
    """Why a managed draft does not become ready by itself. "": no reason now. None: the rule is not for this PR (no record, or the owner set it back).
    pr: {number, headRefOid, statusCheckRollup, mergeable} of an open draft. A conflict is not in the text: the caller knows if an agent corrects it."""
    number, head = pr["number"], pr["headRefOid"]
    if not record(common, number):
        return None
    with lock(common, number):
        arrived(common, number, head)
        held = record(common, number)
        if held.get("back"):
            return None
        reviewed = same_work(top, held, head)
        pushing_now = not held["due"] and on_the_way(held)
        if pushing_now and held.get("hold"):
            return None
        if not pushing_now and not held["due"] and (reviewed or held.get("ready", True)):
            save(common, number, back=True)  # shipit marked it ready before
            return None
        if (held.get("seen") or [None])[0] != head:
            held["seen"] = [head, time.time()]
            save(common, number, seen=held["seen"])
    late = time.time() - held["seen"][1] >= NO_CHECKS_AFTER
    if pushing_now:
        return NO_PUSH if late else ""
    rows = latest(pr["statusCheckRollup"] or [])
    red, _, unknown = failures(top, rows)
    why = [] if reviewed else ["its newest commit has no review of shipit. Review it, then mark the PR ready on GitHub"]
    if red:
        why.append("a check failed")
    elif unknown and late:  # an agent that will correct it keeps the PR under Working
        why.append(UNKNOWN_CHECK)
    elif reviewed and not unknown and pr["mergeable"] != "CONFLICTING":  # GitHub starts no check for a PR with a conflict
        if passed(top, pr):
            if (error := held.get("failed")) and error[0] == head:
                why.append(f"GitHub did not mark it ready: {error[1]}. Mark the PR ready on GitHub")
        elif late and not rows:
            why.append(NO_CHECKS)
        elif late and all(map(_ended, rows)) and (job := ci_job(top)) and not tests_passed(rows, job):
            why.append(f"the checks ended, but the CI test job `{job}` did not run. Open the PR on GitHub, and start that job")
    return " · ".join(why)


def promote_all(top, common, prs, note=print):
    """promote() for each PR of a list of open PRs, and correct isDraft in the list. A PR that fails now gets the next look."""
    for p in prs:
        try:
            if promote(top, common, p["number"], p.get("isDraft", True)):
                p["isDraft"] = False
        except (Stop, OSError, ValueError, subprocess.TimeoutExpired) as e:
            note(f"PR {p['number']}: not marked ready: {e}")
