"""Tells from the file names whether a change is a change of a page that a person sees. No agent decides it."""

import re
from fnmatch import fnmatch
from pathlib import Path

from shell import run

UI = (".tsx", ".jsx", ".vue", ".svelte", ".html", ".css")
SCRIPT = (".js", ".mjs", ".ts")  # each one can be a page or a server


def listed(wt):
    """The patterns of the list `## UI files` in AGENTS.md (a repo with none: CLAUDE.md), or None when there is no list."""
    path = next((p for name in ("AGENTS.md", "CLAUDE.md") if (p := Path(wt) / name).exists()), None)
    section = re.split(r"(?m)^## UI files\b.*\n", path.read_text() if path else "", maxsplit=1)
    if len(section) == 1:
        return None
    return re.findall(r"`([^`]+)`", re.split(r"(?m)^#{1,2} ", section[1], maxsplit=1)[0])


def has_page(wt):
    return any(not f.startswith("docs/") for f in run("git", "ls-files", "-z", "*.html", cwd=wt).split("\0") if f)


def changes_page(wt, files):
    """True when a person can see the change in a browser. A repo with a page and no list: each script counts, because a rule too many costs less than a page that nobody checks."""
    files = [f for f in files if not f.startswith("docs/")]
    if any("web" in Path(f).parts[:-1] or f.endswith(UI) for f in files):
        return True
    patterns = listed(wt)
    if patterns is None:
        return any(f.endswith(SCRIPT) for f in files) and has_page(wt)
    return any(fnmatch(f, p) for f in files for p in patterns)
