"""Makes the folder of a work chat: a new git worktree with a new branch, next to the main folder of the repo.

It starts from the newest main of GitHub, so the uncommitted changes of the owner stay out of it.
"""

import re
import subprocess
import time
from contextlib import suppress

from repos import git


def start_point(folder):
    """The main branch on GitHub, or the last commit of a repo with no GitHub."""
    with suppress(subprocess.TimeoutExpired):  # no network: the last main that this Mac knows
        subprocess.run(["git", "fetch", "-q", "origin"], cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, timeout=40)
    head = git(folder, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    return next((b for b in (head, "origin/main", "origin/master") if b and git(folder, "rev-parse", "--verify", "-q", b)), "HEAD")


def make(folder, title):
    """Return the new folder. Its name is also the name of the branch, and no other chat had it."""
    words = re.sub(r"[^a-z0-9]+", "-", title.lower())[:40].strip("-")
    name = "-".join(x for x in ("work", words, str(time.time_ns() // 1_000_000)) if x)
    path = folder.parent / f"{folder.name}-worktrees" / name
    # --no-track: a plain `git push` of the agent must not go to main.
    r = subprocess.run(["git", "worktree", "add", "-q", "--no-track", "-b", name, str(path), start_point(folder)], cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=50)
    if r.returncode:
        raise ValueError(f"git made no folder for the chat: {r.stderr.strip()[-300:]}")
    return path
