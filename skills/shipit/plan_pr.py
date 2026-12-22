"""Merge a PR of only plan text without the owner. Run it from the app repo's main folder: python3 plan_pr.py <chunk number>

The owner's yes in /irs:ready is the review of the plan, so the plan PR needs no second review by the owner.
Owner: "any documentatioin only mrs should be done automatically". wave.py also merges each other open PR of only plan text.
It merges only when all of these are true:
- each changed file is plan text: plan.md, a file under docs/, a README.md, the root AGENTS.md or the root CLAUDE.md;
- the checks pass, or the repo has no CI;
- the file `.git/irs-owner-merges` does not exist.
It never uses `--admin`, so a rule of the repo (for example a required review) still stops it.
It prints one line: `plan PR: merged #<n>` or `plan PR: not merged: <why>`. wave.py and ahead.py use merge() too.
"""

import json
import subprocess
import sys
from pathlib import Path

from checks import line, wait_checks

BRANCH = "plan-chunk-"
OFF = "irs-owner-merges"


def plan_file(path):
    """True for a file that a plan session writes."""
    return path in ("plan.md", "AGENTS.md", "CLAUDE.md") or path.startswith("docs/") or Path(path).name == "README.md"


def gh(cwd, *args):
    """(exit code, output or error) of one gh command. No gh counts as a failed command."""
    try:
        r = subprocess.run(["gh", *args], cwd=cwd, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)
    return r.returncode, (r.stdout if r.returncode == 0 else r.stderr).strip()


def find(n, cwd=None):
    """The open plan PR of chunk n as {number, headRefOid, files}, or (None, why)."""
    code, out = gh(cwd, "pr", "list", "--state", "open", "--head", f"{BRANCH}{n}", "--json", "number,headRefOid,files")
    if code:
        return None, f"gh pr list failed: {out[-300:]}"
    prs = json.loads(out or "[]")
    return (prs[0], "") if prs else (None, f"no open PR for the branch {BRANCH}{n}")


def merge(pr, cwd=None, timeout=570):
    """Merge one plan PR. pr: {number, headRefOid, files}. timeout 0: do not wait for the checks.
    Return (True, "#<n>") or (False, why). Each doubt leaves the PR for the owner."""
    number = str(pr["number"])
    common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=cwd, capture_output=True, text=True).stdout.strip()
    if common and (Path(cwd or ".") / common / OFF).exists():
        return False, f"#{number}: auto-merge is off (.git/{OFF})"
    other = [f["path"] for f in pr.get("files") or [] if not plan_file(f["path"])]
    if other or not pr.get("files"):
        return False, f"#{number} changes files that are not plan text: {', '.join(other[:5]) or 'no file list'}"
    state, failed = wait_checks(number, cwd, timeout)
    if state in ("failed", "pending"):
        return False, f"#{number}: {line(state, failed, timeout)}"
    code, out = gh(cwd, "pr", "merge", number, "--squash", "--delete-branch", "--match-head-commit", pr["headRefOid"])
    if code:
        _, now = gh(cwd, "pr", "view", number, "--json", "state", "-q", ".state")
        if now != "MERGED":  # the merge can work and only the delete of the local branch fail
            return False, f"#{number}: gh pr merge failed: {out[-300:]}"
    return True, f"#{number}"


def merge_chunk(n, cwd=None, timeout=570):
    """Find and merge the plan PR of chunk n. Return (merged, "#<n>" or why)."""
    pr, why = find(n, cwd)
    return merge(pr, cwd, timeout) if pr else (False, why)


if __name__ == "__main__":
    ok, text = merge_chunk(int(sys.argv[1]))
    print(f"plan PR: merged {text}" if ok else f"plan PR: not merged: {text}")
