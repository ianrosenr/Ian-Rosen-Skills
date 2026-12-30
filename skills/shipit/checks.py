"""Wait for the CI checks of a PR and print one line. Run: python3 checks.py <PR# or URL> [timeout seconds]

Used by build.py and plan_pr.py. It polls `gh pr checks` and uses no model tokens.
It always exits 0. The line is `checks: pass`, `checks: failed: <name> <link>; ...`, `checks: not done after <n> s`, `checks: not started: the PR has a conflict with main` or `checks: none (repo has no CI)`.
"""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

from repo_tests import ci_job, of_job

INTERVAL = 15


def summarize(checks, job=""):
    """Return ("pass" | "failed" | "pending", failed checks). No checks yet counts as pending. job: the CI test job, that must run and not be skipped."""
    if not checks or any(c["bucket"] == "pending" for c in checks):
        return "pending", []
    failed = [c for c in checks if c["bucket"] in ("fail", "cancel")]
    parts = of_job([c["name"] for c in checks], job) if job else []
    failed += [c for c in checks if c["name"] in parts and c["bucket"] == "skipping"]
    if job and not parts and not failed:
        return "pending", []
    return ("failed" if failed else "pass"), failed


FAILED = {"FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE", "STALE"}


def latest(rows):
    """`statusCheckRollup` without the runs that a newer run of the same check replaced: the old run was cancelled, or it ended before the newer one started.
    Two runs at the same time (for example of `push` and of `pull_request`) both count."""
    def key(row):
        return (row.get("workflowName"), row["name"]) if row.get("name") else None

    def replaced(old):
        end = old.get("completedAt") if old.get("conclusion") else None
        return any(key(new) == key(old) and new is not old and (new.get("startedAt") or "") > (old.get("startedAt") or "")
                   and (old.get("conclusion") == "CANCELLED" or end and new["startedAt"] >= end) for new in rows)

    return [r for r in rows if not (key(r) and replaced(r))]


def rollup_state(rows):
    """The checks of a PR in one word, from `statusCheckRollup`: passed, running, failed or none. A skipped check counts as passed, as in summarize()."""
    said = [str(r.get("conclusion") or r.get("state") or "").upper() for r in latest(rows or [])]
    if any(s in FAILED for s in said):
        return "failed"
    if any(s not in ("SUCCESS", "NEUTRAL", "SKIPPED") for s in said):
        return "running"
    return "passed" if said else "none"


ON_KEY = re.compile(r"""^(on|"on"|'on')\s*:(.*)$""")
PR_EVENT = re.compile(r"\b(pull_request|pull_request_target|push)\b")


def on_block(text):
    """Return the text of the top-level `on:` key of a workflow file, or None when the file has no such key."""
    lines = text.splitlines()
    for i, raw in enumerate(lines):
        m = ON_KEY.match(raw)
        if not m:
            continue
        block = [m.group(2)]
        for nxt in lines[i + 1:]:
            if nxt.strip() and not nxt[0].isspace() and not nxt.startswith("#"):
                break  # the next top-level key
            block.append(nxt)
        return "\n".join(block)
    return None


def runs_on_pr(text):
    """True if the workflow can start a check on a PR. A file with no readable `on:` key counts as true, so a doubt waits."""
    block = on_block(text)
    return block is None or bool(PR_EVENT.search(block))


def has_ci(cwd=None):
    """True if the checkout at cwd has a GitHub Actions workflow that a PR or a push starts.

    No such file -> no check can ever start. A workflow with only `workflow_call`, `workflow_dispatch` or `schedule` does not count.
    """
    d = Path(cwd or ".") / ".github" / "workflows"
    return d.is_dir() and any(runs_on_pr(f.read_text(errors="replace")) for f in d.glob("*.y*ml"))


def has_conflict(pr, cwd=None):
    """True when GitHub says that the PR has a conflict with its base. No clear answer is False."""
    try:
        return json.loads(subprocess.run(["gh", "pr", "view", str(pr), "--json", "mergeable"], cwd=cwd, capture_output=True, text=True, timeout=120).stdout)["mergeable"] == "CONFLICTING"
    except (ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return False


def wait_checks(pr, cwd=None, timeout=570):
    """Poll the PR's checks until none is pending. Return (state, failed); state "pending" means timeout, "none" means no CI.

    "conflict": GitHub starts no `pull_request` workflow for a PR with a conflict, so a wait never ends. It needs two such looks in a row: the first answer after a push can be old.
    """
    if not has_ci(cwd):
        return "none", []
    job = ci_job(cwd)
    end, conflicts = time.monotonic() + timeout, 0
    while True:
        try:
            checks = json.loads(subprocess.run(["gh", "pr", "checks", str(pr), "--json", "name,bucket,link"], cwd=cwd, capture_output=True, text=True, timeout=120).stdout)
        except (ValueError, subprocess.TimeoutExpired):  # "no checks reported": GitHub has not started them yet
            checks = []
        state, failed = summarize(checks, job)
        if state != "pending" or time.monotonic() > end:
            return state, failed
        conflicts = conflicts + 1 if not checks and has_conflict(pr, cwd) else 0
        if conflicts == 2:
            return "conflict", []
        time.sleep(INTERVAL)


def line(state, failed, timeout):
    if state == "none":
        return "checks: none (repo has no CI)"
    if state == "conflict":
        return "checks: not started: the PR has a conflict with main"
    if state == "pending":
        return f"checks: not done after {timeout} s"
    if state == "failed":
        return "checks: failed: " + "; ".join(f"{c['name']} {c['link']}" for c in failed)
    return "checks: pass"


if __name__ == "__main__":
    t = int(sys.argv[2]) if len(sys.argv) > 2 else 570
    print(line(*wait_checks(sys.argv[1], timeout=t), t))
