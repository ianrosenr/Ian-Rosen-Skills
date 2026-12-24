"""Makes the text `input` that a reviewer gets: the facts that a script can find before the review starts."""

import re
import subprocess
import sys
from pathlib import Path

from contracts import session_env
from repo_checks import results

HERE = Path(__file__).resolve().parent
UI = (".tsx", ".jsx", ".vue", ".svelte", ".html", ".css")


def changes_page(files):
    """True when a person can see the change in a browser."""
    return any(not f.startswith("docs/") and ("web" in Path(f).parts[:-1] or f.endswith(UI)) for f in files)


def script(name, *args, cwd):
    """What a script of shipit prints. It failed -> `not run`."""
    r = subprocess.run([sys.executable, str(HERE / name), *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    return r.stdout.strip() if r.stdout.strip() or not r.returncode else "not run"


def notes_text(notes):
    return "\n".join(f"- {n.get('text') if isinstance(n, dict) else n}" for n in notes) or "- none"


def text(wt, base, spec, files, notes=None, replies=None):
    """base: the commit before the item. files: what the reviewer must look at. notes, replies: only when this review gets them."""
    test_cmd = re.search(r"(?m)^chunk:.*\btest_cmd: *`([^`]+)`", spec)
    truth = script("truth.py", "--base", base, cwd=wt)
    warnings = [x for x in truth.splitlines() if x.startswith(("warn:", "block:"))]
    parts = {
        "Changed files": "\n".join(f"- {f}" for f in files) or "- none",
        "Critical": script("automerge.py", base, cwd=wt),
        "Checks": results(wt, test_cmd and test_cmd[1], session_env("reviewer-round1")),
        "truth.py": truth if truth == "not run" else "\n".join(warnings) or "no warning",
    }
    if notes is not None:
        parts["Implementer notes"] = notes_text(notes)
    if replies is not None:
        parts["Replies"] = "\n".join(f"- thread {c['id']} ({c.get('action')}): {c['reply']}" for c in replies) or "- none"
    return "\n\n".join(f"## {name}\n{value}" for name, value in parts.items())
