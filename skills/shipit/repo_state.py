"""What a repo looks like now, so that shipit can see if a reviewer changed something."""

import hashlib
from pathlib import Path

from shell import run

CACHES = ("__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".coverage")  # a test run writes them


def names(wt, *args):
    return [f for f in run("git", *args, "-z", cwd=wt).split("\0") if f]


def repo_state(wt):
    """HEAD, the branch, and one hash for each tracked file that differs from HEAD.
    The other branches and the stash do not count: the items that build at the same time share them."""
    return {"HEAD": run("git", "rev-parse", "HEAD", cwd=wt), "the branch": run("git", "branch", "--show-current", cwd=wt),
            **{f: hashlib.sha256(run("git", "diff", "HEAD", "--", f":(top){f}", cwd=wt).encode()).hexdigest() for f in names(wt, "diff", "HEAD", "--name-only")}}


def new_files(wt):
    """One hash for each file that git does not know and does not ignore. Caches do not count."""
    top = Path(run("git", "rev-parse", "--show-toplevel", cwd=wt))
    files = [top / f for f in names(top, "ls-files", "--others", "--exclude-standard") if not set(Path(f).parts) & set(CACHES)]
    return {str(p.relative_to(top)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.is_file()}


def differences(before, after):
    return sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
