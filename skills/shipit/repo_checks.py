"""Runs the checks of an app before a review: `test_cmd`, and each command of the list `## Checks` in AGENTS.md. The reviewer gets the result, so it runs none of them."""

import re
import subprocess
from pathlib import Path

from shell import run

TIMEOUT = 900  # seconds for one command
LAST = 40  # lines of a check that failed


def commands(agents_md, test_cmd):
    """[(folder, command)]. A line of the list: "- `ruff check .` and `ruff format --check .`", or "- in `web/`: `pnpm test`"."""
    found = [(".", test_cmd)] if test_cmd else []
    section = re.split(r"(?m)^## Checks\b.*\n", agents_md, maxsplit=1)
    for line in re.split(r"(?m)^#{1,2} ", section[1], maxsplit=1)[0].splitlines() if len(section) == 2 else []:
        m = re.match(r"\s*- (?:in `([^`]+)`: *)?((?:`[^`]+`(?:,? and |, )?)+)", line, re.I)
        for command in re.findall(r"`([^`]+)`", m[2]) if m else []:
            found.append((m[1] or ".", command))
    return list(dict.fromkeys(found))


def passed(codes):
    """True or False when the exit codes of results() show it. None: no check ran, or none failed and one did not run to its end."""
    if any(codes):
        return False
    return True if codes and None not in codes else None


def changed(wt):
    return {f for f in run("git", "diff", "HEAD", "--name-only", "-z", cwd=wt).split("\0") if f}


def results(wt, test_cmd, env, codes=None):
    """The text `Checks` for the reviewer. A tracked file that a check changed gets its old content back. codes: a list that gets the exit code of each check, or None for a check that did not run to its end."""
    path, before, out = Path(wt) / "AGENTS.md", changed(wt), []
    text = path.read_text() if path.exists() else ""
    for folder, command in commands(text, test_cmd):
        name = f"`{command}`" + (f" in `{folder}`" if folder != "." else "")
        try:
            r = subprocess.run(["bash", "-c", command], cwd=Path(wt) / folder, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=TIMEOUT)
        except (OSError, subprocess.TimeoutExpired) as e:
            out.append(f"- {name}: not run ({type(e).__name__})")
            if codes is not None:
                codes.append(None)
            continue
        if codes is not None:
            codes.append(r.returncode)
        lines = [x for x in r.stdout.decode(errors="replace").splitlines() if x.strip()]
        if r.returncode:
            out.append(f"- {name}: FAILED, exit code {r.returncode}. Its last lines:\n" + "\n".join(f"  {x[:500]}" for x in lines[-LAST:]))
        else:
            out.append(f"- {name}: pass. {lines[-1].strip()[:300] if lines else 'no output'}")
    if new := changed(wt) - before:
        run("git", "checkout", "-q", "HEAD", "--", *(f":(top){f}" for f in sorted(new)), cwd=wt)
        out.append(f"- these checks changed tracked files, and shipit put the old content back: {', '.join(sorted(new))}")
    if "## Checks" not in text:
        out.append("- lint, format and typecheck: not run. AGENTS.md has no list `## Checks`")
    return "\n".join(out)
