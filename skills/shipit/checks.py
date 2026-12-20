"""Wait for the CI checks of a PR and print one line. Run: python3 checks.py <PR# or URL> [timeout seconds]

Used by shipit build step 7 and by wave.py. It polls `gh pr checks` and uses no model tokens.
It always exits 0. The line is `checks: pass`, `checks: failed: <name> <link>; ...`, `checks: not done after <n> s` or `checks: none (repo has no CI)`.
"""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

INTERVAL = 15


def summarize(checks):
    """Return ("pass" | "failed" | "pending", failed checks). No checks yet counts as pending."""
    if not checks or any(c["bucket"] == "pending" for c in checks):
        return "pending", []
    failed = [c for c in checks if c["bucket"] in ("fail", "cancel")]
    return ("failed" if failed else "pass"), failed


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


def wait_checks(pr, cwd=None, timeout=570):
    """Poll the PR's checks until none is pending. Return (state, failed); state "pending" means timeout, "none" means no CI."""
    if not has_ci(cwd):
        return "none", []
    end = time.monotonic() + timeout
    while True:
        try:
            checks = json.loads(subprocess.run(["gh", "pr", "checks", str(pr), "--json", "name,bucket,link"], cwd=cwd, capture_output=True, text=True, timeout=120).stdout)
        except (ValueError, subprocess.TimeoutExpired):  # "no checks reported": GitHub has not started them yet
            checks = []
        state, failed = summarize(checks)
        if state != "pending" or time.monotonic() > end:
            return state, failed
        time.sleep(INTERVAL)


def line(state, failed, timeout):
    if state == "none":
        return "checks: none (repo has no CI)"
    if state == "pending":
        return f"checks: not done after {timeout} s"
    if state == "failed":
        return "checks: failed: " + "; ".join(f"{c['name']} {c['link']}" for c in failed)
    return "checks: pass"


if __name__ == "__main__":
    t = int(sys.argv[2]) if len(sys.argv) > 2 else 570
    print(line(*wait_checks(sys.argv[1], timeout=t), t))
