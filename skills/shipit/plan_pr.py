"""Merge a PR of only plan text without the owner. Run it from the app repo's main folder: python3 plan_pr.py <chunk number>

The owner's yes in /irs:ready is the review of the plan, so the plan PR needs no second review by the owner.
Owner: "any documentatioin only mrs should be done automatically". wave.py also merges each other open PR of only plan text.
It merges only when all of these are true:
- each changed file is plan text: plan.md, a file under docs/, a README.md, the root AGENTS.md or the root CLAUDE.md;
- the checks pass, or the repo has no CI;
- no agent corrected a failed check of the PR with no review (checks_pr.py);
- it has no hold (holds.py);
- it is not from a fork;
- the file `.git/irs-owner-merges` does not exist.
It never uses `--admin`, so a rule of the repo (for example a required review) still stops it.
It prints one line: `plan PR: merged #<n>` or `plan PR: not merged: <why>`. wave.py and ahead.py use merge() too.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import drafts
import holds
import work_body
from correction import state_file
from run_record import read_json
from checks import line, wait_checks
from plan_md import plan_landed
from shell import Stop, run
from worktrees import drop_merged

BRANCH = "plan-chunk-"
OFF = "irs-owner-merges"


def plan_file(path):
    """True for a file that a plan session writes."""
    return path in ("plan.md", "AGENTS.md", "CLAUDE.md") or path.startswith("docs/") or Path(path).name == "README.md"


def gh(cwd, *args):
    """(exit code, output or error) of one gh command. No gh counts as a failed command."""
    try:
        r = subprocess.run(["gh", *args], cwd=cwd, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)
    return r.returncode, (r.stdout if r.returncode == 0 else r.stderr).strip()


def find(n, cwd=None):
    """The open plan PR of chunk n as {number, headRefName, headRefOid, files}, or (None, why). A PR from a fork can have a branch with the same name: it is never the plan PR."""
    code, out = gh(cwd, "pr", "list", "--state", "open", "--head", f"{BRANCH}{n}", "--json", "number,headRefName,headRefOid,files,isCrossRepository,baseRefName")
    if code:
        return None, f"gh pr list failed: {out[-300:]}"
    prs = [p for p in json.loads(out or "[]") if not p.get("isCrossRepository") and p.get("baseRefName", "main") == "main"]
    return (prs[0], "") if prs else (None, f"no open PR for the branch {BRANCH}{n}")


def merge(pr, cwd=None, timeout=570, stay_on_main=False):
    """Merge one plan PR. pr: {number, headRefName, headRefOid, files, isCrossRepository}. timeout 0: do not wait for the checks.
    Return (True, "#<n>") or (False, why). Each doubt leaves the PR for the owner.
    stay_on_main: the folder must still be on main after the checks. `gh pr merge --delete-branch` can else switch its branch."""
    number = str(pr["number"])
    if pr.get("isCrossRepository"):
        return False, f"#{number} is from a fork"
    common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=cwd, capture_output=True, text=True).stdout.strip()
    if common and (Path(cwd or ".") / common / OFF).exists():
        return False, f"#{number}: auto-merge is off (.git/{OFF})"
    other = [f["path"] for f in pr.get("files") or [] if not plan_file(f["path"])]
    if other or not pr.get("files"):
        return False, f"#{number} changes files that are not plan text: {', '.join(other[:5]) or 'no file list'}"
    if common and (read_json(state_file(Path(cwd or ".") / common, number, "checks")) or {}).get("unreviewed"):
        return False, f"#{number}: an agent corrected a failed check of it, and no reviewer read the result"
    state, failed = wait_checks(number, cwd, timeout)
    if state in ("failed", "pending", "conflict"):
        return False, f"#{number}: {line(state, failed, timeout)}"
    try:
        drafts.promote(cwd or ".", Path(cwd or ".") / common, pr["number"])  # the small PR of shipit home opens as a draft
    except Stop as e:
        return False, f"#{number}: it cannot be marked ready: {e}"
    if stay_on_main and subprocess.run(["git", "branch", "--show-current"], cwd=cwd, capture_output=True, text=True).stdout.strip() != "main":
        return False, f"#{number}: the folder is not on the branch main"
    if common and (hold := holds.find(Path(cwd or ".") / common, number=number, branch=pr.get("headRefName", ""))):  # after the wait: a hold can come in it
        return False, f"#{number}: {holds.said(hold)}"
    code, out = gh(cwd, "pr", "merge", number, "--squash", "--delete-branch", "--match-head-commit", pr["headRefOid"])
    if code:
        _, now = gh(cwd, "pr", "view", number, "--json", "state", "-q", ".state")
        if now != "MERGED":  # the merge can work and only the delete of the local branch fail
            return False, f"#{number}: gh pr merge failed: {out[-300:]}"
    return True, f"#{number}"


def merge_chunk(n, cwd=None, timeout=570, head=None):
    """Find and merge the plan PR of chunk n. Return (merged, "#<n>" or why). head: merge only a PR that has this commit as its head."""
    pr, why = find(n, cwd)
    if pr and head and pr["headRefOid"] != head:
        return False, f"#{pr['number']}: the PR does not have the same last commit as your local branch {BRANCH}{n}"
    return merge(pr, cwd, timeout, stay_on_main=head is not None) if pr else (False, why)


def marked_unread(pr, top):
    """True when a work chat of this Mac keeps that no reviewer read this PR. The text of the PR holds text of an agent, so it is not the only proof."""
    common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=top, capture_output=True, text=True).stdout.strip()
    records = (read_json(p) or {} for p in (Path(top) / common).glob("shipit/work/*/work.json"))
    return any(r.get("unreviewed") and (str(r.get("pr")) == str(pr.get("number")) or r.get("push") == pr["headRefName"]) for r in records)


def merge_open(open_prs, main_plan, top):
    """Merge each open PR of only plan text that can merge. Return (a summary line for each one, True while shipit can still move one)."""
    waits = False
    notes = []
    open_prs = [p for p in open_prs if not p.get("isCrossRepository")]  # anyone can open a fork PR, also with the text of a held PR
    local = run("git", "for-each-ref", "--format=%(refname:short)", f"refs/heads/{BRANCH}*", cwd=top).splitlines()
    on_github = [p["headRefName"] for p in open_prs if p["headRefName"].startswith(BRANCH)]
    for branch in sorted({*local, *on_github}):
        n = branch[len(BRANCH):]
        if not n.isdigit():
            continue  # not a branch of /irs:ready (for example plan-chunk-3-backup)
        pr = next((p for p in open_prs if p["headRefName"] == branch), None)
        if plan_landed(main_plan, int(n)) and (branch not in local or drop_merged(branch, top)):
            continue
        if pr:
            ok, why = merge(pr, top, timeout=0)
            waits = waits or ok or "checks: not done" in why  # after a merge here, the next look reads the new main
            if ok:
                notes.append({"item": f"chunk {n}", "state": "plan merged", "detail": f"{why}: merged by shipit; the items of the chunk start at the next look"})
            elif ": on hold: " in why:
                notes.append({"item": f"chunk {n}", "state": "plan PR", "detail": f"{why}. shipit does not merge it"})
            elif "checks: not done" in why:
                notes.append({"item": f"chunk {n}", "state": "plan PR, checks run", "detail": f"#{pr['number']}: shipit merges it when its checks pass"})
            else:
                notes.append({"item": f"chunk {n}", "state": "plan PR", "detail": f"{why}. shipit did not merge it: review and merge it; then the items of the chunk start"})
        elif plan_landed(main_plan, int(n)):
            notes.append({"item": f"chunk {n}", "state": "old plan branch", "detail": f"the plan of chunk {n} is on main, but {branch} has commits that shipit cannot find in a merged PR, so it keeps the branch. You need nothing from it: git branch -D {branch}"})
        else:
            notes.append({"item": f"chunk {n}", "state": "no plan PR", "detail": f"git push -u origin {branch} && gh pr create --head {branch} --fill; shipit merges it at the next look"})
    for pr in open_prs:  # another PR of only plan text, for example "Plan: T-57 done" (owner: docs-only PRs merge automatically)
        branch = pr["headRefName"]
        if branch.startswith(BRANCH) or re.match(r"t-\d+-", branch) or pr.get("isDraft") or not pr.get("files"):
            continue  # an item PR goes through automerge.py
        if work_body.unread_left(pr.get("body") or "") or marked_unread(pr, top):
            continue  # a PR of a work chat that no reviewer read: the owner merges it
        if not all(plan_file(f["path"]) for f in pr["files"]):
            continue
        ok, why = merge(pr, top, timeout=0)
        waits = waits or ok or "checks: not done" in why
        if ok:
            notes.append({"item": f"PR {why}", "state": "docs merged", "detail": f"{branch}: only plan text, merged by shipit"})
        elif "checks: not done" not in why:
            todo = "shipit does not merge it" if ": on hold: " in why else "shipit did not merge it: review and merge it"
            notes.append({"item": f"PR #{pr['number']}", "state": "docs PR", "detail": f"{why}. {todo}"})
    return notes, waits


if __name__ == "__main__":
    ok, text = merge_chunk(int(sys.argv[1]))
    print(f"plan PR: merged {text}" if ok else f"plan PR: not merged: {text}")
