"""The report of a session that wrote none, and what the owner does with an item that stopped."""

import re
import subprocess
import time
from pathlib import Path

from sessions import plugin_commit

# Saves a report for the daily review. A computer without this script keeps only the local file.
ADD_REPORT = Path.home() / "Projects" / "shipit-reports" / "add-report.sh"


def fact(report, name):
    m = re.search(rf"^\| {name} \| (.*?) \|$", report, re.M)
    return m.group(1) if m else ""


def stopped_next(tid, result, wt):
    """What the owner does with an item that has a report and no PR."""
    if result.startswith("clean"):
        return f"the review was clean, but there is no PR: ask Claude in {wt} to push the branch and open the PR"
    if result.startswith("andon"):
        return f"answer the question in the report: /irs:implementme {tid} in {wt}, then /irs:shipit there, in a new session"
    return (f"its branch stays in {wt}. To finish it: ask Claude there to fix the open findings of the report and to open the PR. "
            f"To build it from zero: git worktree remove --force {wt}, then /irs:shipit. Optional: /irs:retro {tid}")


def failure_report(repo, tid, plan_line, problem, reply, pr, stats, run_dir):
    """Text of the report for a session that ended without its own report. Same headings as report-template.md."""
    reply = "\n".join(f"    {text}" for text in (reply.strip() or "(empty)").splitlines())
    cost = ", ".join(f"{k} {v}" for k, v in stats.items()) or "not known: the session gave no valid JSON"
    title = plan_line.split(f"{tid}: ", 1)[-1].split(": ", 1)[0].split(" | ", 1)[0]
    number = pr and pr.rstrip("/").split("/")[-1]
    return f"""# Shipit report: {repo} {tid} {title}

wave.py wrote this report, because the session wrote none.

## Facts
| fact | value |
|---|---|
| repo | {repo} |
| item | {tid}: {title.replace("|", "/")} |
| item type | not known |
| mode | build (wave) |
| date | {time.strftime("%Y-%m-%d")} |
| result | not clean ({problem}) |
| PR | {f"#{number}" if pr else "no PR"} |
| CI checks | {"not checked" if pr else "no PR"} |
| plugin commit | {plugin_commit() or "not recorded"} |
| skill versions | not known |
| agent types | not known |
| learn mode | not known |

## Task
{plan_line}

## Outcome
- Review rounds: not known.
- Andons: not known.
- Owner steps: not known.
- Failure: {problem}.

## Steps
1. The session ended: {problem}. The last part of its output:

{reply}

## Change size
not known

## Review findings
none: not known, because the session wrote no report.

## Deviations from the skill
- {problem}. Cause: not known. Read the session's output above.

## Cost
Session: {cost}.

## Time
- Run: {stats.get("minutes", "not known")} min.

## Skill changes suggested
none: wave.py does not look for the cause.

## Next
Run dir: {run_dir}
"""


def save_failure_report(text, run_dir, name, add_report=None):
    """Write the report and give it to add-report.sh. Return where it is. A failed save never stops the wave.
    The name is not report.md: that is the report of a build."""
    path = run_dir / "wave-failure.md"
    path.write_text(text)
    return f"failure report: {save_report(path, name, add_report)}"


def save_report(path, name, add_report=None):
    """Give a report to add-report.sh. Return where it is now, with the reason when it is not saved."""
    add_report = add_report or ADD_REPORT  # read here, not in the signature: a test can then replace it
    if not add_report.exists():
        return str(path)
    try:
        for _ in range(2):  # add-report.sh refuses a bad format once, then saves it with a note. Some facts are not known here.
            r = subprocess.run([str(add_report), str(path), name], capture_output=True, text=True, timeout=120)
            if r.returncode == 0:
                break
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"{path} (not saved in {add_report.parent}: {e})"
    if r.returncode:
        return f"{path} (not saved in {add_report.parent}: {r.stderr.strip()[-200:]})"
    warning = f" ({r.stderr.strip()[-200:]})" if "not pushed" in r.stderr else ""
    return f"{r.stdout.strip().splitlines()[-1] if r.stdout.strip() else path}{warning}"


def has_report(run_dir, start):
    """True when this run wrote report.md. An older file is from an earlier run."""
    path = run_dir / "report.md"
    return path.exists() and path.stat().st_mtime >= start
