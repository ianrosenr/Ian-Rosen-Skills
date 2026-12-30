"""The worktree and the branch of an item: what is in them, and how to move, update or remove them."""

import re
import subprocess
import time

import automerge
import decisions_md
import drafts
from implementme_md import compared
from plan_md import check_items, plan_checks
from shell import Stop, common_dir, run, stop


def earlier_build(wt, base, planned_on):
    """True when the branch has commits of an earlier build. planned_on: the commit that the planning session read.
    It can be the head of the PR of another item, and a squash merge never puts that commit on main."""
    head = run("git", "rev-parse", "HEAD", cwd=wt)
    return head != planned_on and bool(subprocess.run(["git", "merge-base", "--is-ancestor", head, base], cwd=wt).returncode)


def plan_stale(wt, base, implementme, planned_on=""):
    """True when `base` differs from what the planning session read, in a file or a decision that this IMPLEMENTME.md names."""
    if earlier_build(wt, base, planned_on):
        return False  # build.py handles that
    at = lambda ref: decisions_md.rows(decisions_md.table(*(run("git", "show", f"{ref}:{f}", cwd=wt, check=False) for f in (decisions_md.FILE, "plan.md"))))  # noqa: E731
    before, now = at("HEAD"), at(base)
    named = decisions_md.ID.findall(implementme.split("\n## Decisions that apply", 1)[-1].split("\n## ", 1)[0])
    if any(before.get(d, {}).get("rule") != now.get(d, {}).get("rule") for d in named):
        return True
    changed = compared(run("git", "diff", "--no-renames", "--name-only", "HEAD", base, cwd=wt).splitlines())
    files = implementme.split("\n## Files", 1)[-1].split("\n## ", 1)[0]
    return bool(compared(f.split(":")[0] for f in re.findall(r"`([^`]+)`", files)) & changed)  # reuse lines say `path:function`


def plan_changes(wt, implementme, planned_on, old_line, line):
    """What changed after an earlier plan: the files that it names, and the line of its item. old_line: the file with the line that it read."""
    names = [f.split(":")[0] for f in re.findall(r"`([^`]+)`", implementme.split("\n## Files", 1)[-1].split("\n## ", 1)[0])]
    diff = run("git", "diff", "--no-renames", planned_on, "HEAD", "--", *names, cwd=wt, check=False) if planned_on and names else ""
    old = old_line.read_text().strip() if old_line.exists() else line
    return "\n".join([*([f"The line was: {old}", f"The line is now: {line}"] if old != line.strip() else []), diff[:30000]]).strip()


def move_to(wt, base):
    """Put the branch of a planned item on `base`. Its IMPLEMENTME.md is not in git, so it stays. Return False when git refuses."""
    branch = run("git", "branch", "--show-current", cwd=wt)
    run("git", "checkout", "-q", "--no-track", *(["-B", branch] if branch else ["--detach"]), base, cwd=wt, check=False)
    return run("git", "rev-parse", "HEAD", cwd=wt) == run("git", "rev-parse", base, cwd=wt)


def solve_plan(folder):
    """Solve a conflict in plan.md, in a folder where the merge of main stopped: the plan.md of main, with the checks of the PR.
    Return True, or False when the PR changes more there than checks, or a side has no plan.md."""
    try:
        before, ours = (run("git", "show", f"{ref}:plan.md", cwd=folder) for ref in (run("git", "merge-base", "HEAD", "MERGE_HEAD", cwd=folder), "HEAD"))
        ids = plan_checks(before, ours)
        if ids is None:
            return False
        run("git", "checkout", "-q", "--theirs", "plan.md", cwd=folder)  # the plan.md of main
    except Stop:  # plan.md is new on both sides, or one side deleted it
        return False
    with (folder / "plan.md").open(newline="") as f:  # keep each line end
        main = f.read()
    with (folder / "plan.md").open("w", newline="") as f:
        f.write(check_items(main, ids))
    run("git", "add", "plan.md", cwd=folder)
    return True


def update_branch(top, folder, branch):
    """Put the newest main into the branch of a PR and push it, never with force. Return None, or the conflict that an agent or the owner must correct.
    Two PRs that check items on lines near each other always conflict in plan.md, so that conflict is solved here."""
    run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)  # of a run that was killed. Never `prune`: it also drops worktrees of the owner
    run("git", "worktree", "add", "-q", "--detach", str(folder), f"origin/{branch}", cwd=top)
    try:
        before = run("git", "rev-parse", "HEAD", cwd=folder)
        try:
            run("git", "merge", "-q", "--no-edit", "-m", f"Merge main into {branch}", "origin/main", cwd=folder)
        except Stop as e:
            files = run("git", "diff", "--name-only", "--diff-filter=U", cwd=folder).splitlines()
            if files != ["plan.md"]:
                return f"conflict with main in {', '.join(files)}" if files else str(e)
            if not solve_plan(folder):
                return "conflict with main in plan.md, and the PR changes more there than the check of its item"
            run("git", "commit", "-q", "--no-edit", cwd=folder)
        with drafts.pushing(top, common_dir(top), branch, run("git", "rev-parse", "HEAD", cwd=folder), merged_into=before):
            run("git", "push", "-q", "origin", f"HEAD:refs/heads/{branch}", cwd=folder)
    finally:
        run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)


def make_branch(wt, tid, line):
    """Make the branch t-<n>-<slug> of an item from HEAD. The folder has one -> keep it."""
    if run("git", "branch", "--show-current", cwd=wt).startswith(f"t-{tid[2:]}-"):
        return
    name = re.sub(r"^- \[.\] T-\d+: ", "", line).split(":", 1)[0].split(" (", 1)[0]
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40].strip("-") or "item"
    branch, k = f"t-{tid[2:]}-{slug}", 2
    while run("git", "branch", "--list", branch, cwd=wt):  # the branch of an earlier build stays
        branch, k = f"t-{tid[2:]}-{slug}-{k}", k + 1
    run("git", "checkout", "-q", "-b", branch, cwd=wt)


def lost_build(wt, base, planned_on=""):
    """True when the worktree has commits, changes or new files of a build, or git cannot tell. A new start would delete them."""
    try:
        commits = run("git", "log", "--format=%s", f"{base}..HEAD", *([f"^{planned_on}"] if planned_on else []), cwd=wt)
        changes = run("git", "status", "--porcelain", cwd=wt).splitlines()
    except Stop:
        return True
    return bool(commits or [c for c in changes if c != "?? IMPLEMENTME.md"])


def drop_merged(branch, top):
    """Delete a local branch when a merged PR or main has all its commits. Return False when it stays: its commits can be the only copy."""
    heads = run("gh", "pr", "list", "--state", "merged", "--head", branch, "--json", "headRefOid", "-q", ".[].headRefOid", cwd=top, check=False).split()
    if not any(automerge.git(top, "merge-base", "--is-ancestor", f"refs/heads/{branch}", ref) is not None for ref in ["origin/main", *heads]):
        return False
    run("git", "branch", "-D", branch, cwd=top, check=False)  # fails for a branch in a worktree: kept
    return True


def remove(wt, top):
    branch = run("git", "branch", "--show-current", cwd=wt, check=False)
    run("git", "worktree", "remove", "--force", str(wt), cwd=top, check=False)
    if branch:
        run("git", "branch", "-D", branch, cwd=top, check=False)


def save_partial(wt, before, name):
    """Put the work after the commit `before` on a branch `old/<branch>-<name>-<sha>`, and put the branch back on `before`. Return that branch, or None: no work.
    IMPLEMENTME.md stays as it is. The commit runs the hooks of the repo: a hook that refuses it stops the run, and nothing is lost."""
    branch = run("git", "branch", "--show-current", cwd=wt)
    if not branch:
        stop(f"{wt} has no current branch. Look at `git status` there")
    head = run("git", "rev-parse", "HEAD", cwd=wt)
    dirty = [x for x in run("git", "status", "--porcelain", "--untracked-files=all", cwd=wt).splitlines() if not x.endswith("IMPLEMENTME.md")]
    if head == before and not dirty:
        return None
    file = wt / "IMPLEMENTME.md"
    text = file.read_text() if file.exists() else None
    old = f"old/{branch}-{name}-{head[:7]}-{time.strftime('%H%M%S')}"
    if run("git", "diff", "--name-only", "--diff-filter=U", cwd=wt):  # a merge stopped at a conflict: git makes no branch before each file is added
        run("git", "add", "-A", "--", ":/", ":(top,exclude)IMPLEMENTME.md", cwd=wt)
    run("git", "checkout", "-q", "-b", old, cwd=wt)
    if dirty:
        try:
            run("git", "add", "-A", "--", ":/", ":(top,exclude)IMPLEMENTME.md", cwd=wt)
            run("git", "commit", "-q", "-m", f"Half-done work of {name}", cwd=wt)
        except Stop as e:
            run("git", "checkout", "-q", branch, cwd=wt)
            run("git", "branch", "-D", old, cwd=wt)
            stop(f"shipit cannot save the half-done work in {wt}: {e}. Commit it or remove it there, then start again")
    run("git", "checkout", "-q", "-f", branch, cwd=wt)
    run("git", "reset", "-q", "--hard", before, cwd=wt)
    if text is not None:
        file.write_text(text)
    return old
