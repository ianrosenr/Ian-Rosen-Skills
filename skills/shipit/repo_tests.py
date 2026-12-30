"""The tests of a repo, as the list `## Checks` of its AGENTS.md names them. A repo without these lines works as before.

- Test command: `uv run pytest`   the command that an agent uses for its tests, and that shipit runs before a review
- CI test job: `tests`            the job on GitHub that runs all tests. A PR is ready only when this job is green.
                                  `tests` also means `tests (1)` and `tests (2)` of a matrix. No such job -> `none`
"""

import re
import subprocess


def named(agents_md, what):
    """The value of the line `- <what>: `value``, or ""."""
    section = re.split(r"(?m)^## Checks\b.*\n", agents_md, maxsplit=1)
    text = re.split(r"(?m)^#{1,2} ", section[1], maxsplit=1)[0] if len(section) == 2 else ""
    m = re.search(rf"(?m)^- {re.escape(what)}: *`([^`]+)`", text)
    return m[1].strip() if m and m[1].strip().lower() != "none" else ""


def ci_job(top):
    """The CI test job from main on GitHub, so a branch cannot change its own rule. "" when the repo names none."""
    r = subprocess.run(["git", "cat-file", "--batch", "--follow-symlinks"], cwd=top, input=b"origin/main:AGENTS.md\n", capture_output=True)  # AGENTS.md can be a link to CLAUDE.md
    return named(r.stdout.decode(errors="replace"), "CI test job")


def of_job(names, job):
    """The names that belong to the job: the job itself and the parts of its matrix."""
    return [n for n in names if n == job or n.startswith(f"{job} (")]
