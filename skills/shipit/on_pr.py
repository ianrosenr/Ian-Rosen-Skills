"""An item that is built on the open PR of the item that it needs. wave.py starts it, and build.py builds it.

It gets its review at once, but its own PR opens only after the owner merged the first PR. Then `move_to_main` puts its branch on main.
A squash merge puts the first PR on main as one new commit. So git gets the commit that the item was built on as the start of both sides.
"""

import subprocess

from automerge import NOT_REVIEWED
from shell import Stop, run


def start(wt, on):
    """What state.json keeps. on: the head of the open PR."""
    return {"on": on, "on_start": run("git", "merge-base", "origin/main", on, cwd=wt)}


def move_to_main(wt, on, branch):
    """The commit that has the work of the branch and the newest main, or None: they conflict. It changes no file and no branch."""
    r = subprocess.run(["git", "merge-tree", "--write-tree", "--no-messages", f"--merge-base={on}", "HEAD", "origin/main"], cwd=wt, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if r.returncode == 1:
        return None
    if r.returncode:
        raise Stop(f"git cannot put {branch} on main: {r.stderr.strip()[-300:]}")
    return run("git", "commit-tree", r.stdout.split()[0], "-p", "HEAD", "-p", "origin/main", "-m", f"Merge main into {branch}", cwd=wt)


def changed_since(wt, on, on_start):
    """The files of the first PR that are not on main as the item saw them. The owner asked for a change there -> the item needs a new review."""
    names = lambda *refs: {f for f in run("git", "diff", "--no-renames", "--name-only", "-z", *refs, cwd=wt).split("\0") if f}  # noqa: E731
    return sorted((names(on_start, on) & names(on, "origin/main")) - set(NOT_REVIEWED))
