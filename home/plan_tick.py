"""Checks a finished item in plan.md on GitHub: a small PR that changes only that, merged when its checks pass.

Owner, 2026-12-27: "merges that just change the plan are always allowed to go without my approval".
The merge is the one of shipit (plan_pr.py): it never uses --admin, and the file `.git/irs-owner-merges` turns it off.
"""

import json
import threading
from pathlib import Path

import drafts
import plan_pr
from plan_md import check_items, plan_checks
from shell import Stop, common_dir, run

ONE = threading.Lock()  # one change of a plan at a time: two of them would conflict on lines near each other
FILES = "number,url,headRefName,headRefOid,files,isCrossRepository"


def open_pr(top, plan, tid):
    """An open PR that checks exactly this item and changes no other file: for example one that a chat opened. Or None."""
    for pr in json.loads(run("gh", "pr", "list", "--state", "open", "--limit", "50", "--json", FILES, cwd=top) or "[]"):
        if pr.get("isCrossRepository") or [f["path"] for f in pr.get("files") or []] != ["plan.md"]:  # anyone can open a fork PR
            continue
        run("git", "fetch", "-q", "origin", f"pull/{pr['number']}/head", cwd=top, check=False)
        if plan_checks(plan, run("git", "show", f"{pr['headRefOid']}:plan.md", cwd=top, check=False)) == {tid}:
            return pr
    return None


def new_pr(top, tid):
    """Make the change in its own worktree, so the main folder of the owner stays as it is."""
    branch = f"done-{tid.lower()}"  # not `t-<n>-`: that is the branch of a build
    folder = top.parent / f"{top.name}-worktrees" / branch
    run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)  # of a try that was cut off
    run("git", "worktree", "add", "-q", "--detach", str(folder), "origin/main", cwd=top)
    try:
        with (folder / "plan.md").open(newline="") as f:  # keep each line end
            before = f.read()
        after = check_items(before, {tid})
        if plan_checks(before, after) != {tid}:
            raise ValueError(f"plan.md needs more than the check of {tid}. Look at its line")
        with (folder / "plan.md").open("w", newline="") as f:
            f.write(after)
        run("git", "commit", "-q", "-m", f"Plan: {tid} done", "plan.md", cwd=folder)
        sha = run("git", "rev-parse", "HEAD", cwd=folder)
        with drafts.pushing(top, common_dir(top), branch, sha):
            run("git", "push", "-q", "--force", "origin", f"HEAD:refs/heads/{branch}", cwd=folder)  # only this file makes this branch
    finally:
        run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)
    text = f"{tid} is done: its PR is merged, or the owner did it. This PR only checks its box in plan.md. The app merges it when its checks pass."
    url = drafts.create(top, ["--head", branch, "--base", "main", "--title", f"Plan: {tid} done", "--body", text], print).splitlines()[-1]
    number = int(url.rsplit("/", 1)[-1])
    drafts.register(common_dir(top), number, branch, sha)
    return {"number": number, "url": url, "headRefName": branch, "headRefOid": sha, "files": [{"path": "plan.md"}]}


def main_plan(top):
    run("git", "fetch", "-q", "origin", "main", cwd=top)
    return run("git", "show", "origin/main:plan.md", cwd=top)


def tick(folder, tid):
    """Return "" when main has the item checked, else why not, in words for the owner."""
    top = Path(folder)
    with ONE:
        try:
            plan = main_plan(top)
            if check_items(plan, {tid}) == plan:  # it is checked already
                return ""
            pr = open_pr(top, plan, tid) or new_pr(top, tid)
            merged, why = plan_pr.merge(pr, top)
            if not merged:
                return f"{pr['url']} is not merged. {why}"
            plan = main_plan(top)  # believe only main
            return "" if check_items(plan, {tid}) == plan else f"{pr['url']} is merged, but plan.md on main does not show the check of {tid}"
        except (Stop, OSError, ValueError) as e:
            return str(e)
