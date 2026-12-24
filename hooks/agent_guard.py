"""Hooks that hold the limits of the shipit subagents. Exit code 2 blocks the tool call.

- PreToolUse (Agent, Bash): the main session of shipit never waits with `sleep`. A headless one starts the implementer and the reviewer in the foreground.
  The Agent tool of an interactive session has no foreground option, so there the subagent runs in the background.
- PreToolUse (Bash): the implementer and the reviewer never push and never open or merge a PR.
  They also never skip a git hook (`--no-verify`, `git commit -n`): the pre-commit hook of the owner looks for secrets.
  A headless agent (build.py) has no `agent_type`. Its IRS_ROLE says who it is.
- SubagentStart and SubagentStop (reviewer): compare HEAD and the tracked files before and after the review.
  A change blocks the push and the PR of that session. Untracked files (test caches) do not count.
shortcut: it reads the text of the command, so a script that pushes is not found. Use a container for a full limit.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

AGENTS = {"irs:implementer", "irs:reviewer"}
SHIPIT_ROLES = {"shipit", "wave-shipit"}
SLEEP = re.compile(r"\s*sleep\s+\d")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?^\s*\2\s*$", re.S | re.M)
OPTIONS = r"(?:\s+-\S+(?:\s+[^\s;&|]+)??)*"
QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", re.S)
GIT = r"(?:^|[;&|(]|\$\()\s*(?:\w+=\S*\s+)*git" + OPTIONS
# git takes each unique start of a long option. In a group of short ones, `n` counts only after options that take no value: `-mnew` is a message.
SKIP_HOOKS = re.compile(rf"{GIT}\s+(?:[a-z-]+\b[^;&|\n]*\s--no-veri\w*|commit\b[^;&|\n]*\s-[aeiopqsvz]*n\w*(?=[\s;&|)]|$))", re.M)
PUBLISH = re.compile(rf"(?:^|[;&|(]|\$\()\s*(?:\w+=\S*\s+)*(?:git{OPTIONS}\s+push|gh\s+pr\s+(?:create|merge))\b", re.M)


def publishes(command):
    """True when the command pushes, or opens or merges a PR. The text of a heredoc is file content, so it does not count."""
    return bool(PUBLISH.search(HEREDOC.sub("", command)))


def skips_hooks(command):
    """True when a git command skips the hooks of the repo. A quoted text (a commit message) does not count."""
    return bool(SKIP_HOOKS.search(QUOTED.sub("''", HEREDOC.sub("", command)).replace("\\\n", " ")))


def slow_wait(data):
    """Why this call of the main shipit session wastes time, or None."""
    if os.environ.get("IRS_ROLE") not in SHIPIT_ROLES or data.get("agent_type"):
        return None
    args = data.get("tool_input", {})
    headless = os.environ["IRS_ROLE"] == "wave-shipit"
    if headless and data.get("tool_name") == "Agent" and args.get("subagent_type") in AGENTS and args.get("run_in_background") is not False:
        return "Start this subagent again with `run_in_background: false`. The call then returns its report at once when it ends."
    if data.get("tool_name") == "Bash" and SLEEP.match(args.get("command", "")):
        return "Never wait with `sleep`: it hides the notification of a subagent that is done. End your turn. The notification starts you again."
    return None


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, errors="replace", check=False).stdout


def state(cwd):
    """HEAD, and one hash per tracked file that differs from HEAD."""
    files = [f for f in git(cwd, "diff", "HEAD", "--name-only", "-z").split("\0") if f]
    top = git(cwd, "rev-parse", "--show-toplevel").strip()
    return {"HEAD": git(cwd, "rev-parse", "HEAD").strip()} | {
        f: hashlib.sha256(git(top, "diff", "HEAD", "--", f).encode()).hexdigest() for f in files
    }


def main() -> int:
    data = json.load(sys.stdin)
    event, agent, cwd, session = (data.get(k, "") for k in ("hook_event_name", "agent_type", "cwd", "session_id"))
    agent = agent or f"irs:{os.environ.get('IRS_ROLE', '')}"
    if event == "PreToolUse":
        if reason := slow_wait(data):
            print(reason, file=sys.stderr)
            return 2
        command = data.get("tool_input", {}).get("command", "")
        if agent in AGENTS and skips_hooks(command):
            print(f"{agent} never skips a git hook. Commit with no `--no-verify` and no `-n`. The hook finds a problem -> correct it, or return `failing` with its message.", file=sys.stderr)
            return 2
        if not publishes(command):
            return 0
        if agent in AGENTS:
            print(f"{agent} never pushes and never opens or merges a PR: shipit does that after the review.", file=sys.stderr)
            return 2
    elif agent != "irs:reviewer":
        return 0
    git_dir = git(cwd, "rev-parse", "--absolute-git-dir").strip()
    if not git_dir:
        return 0
    folder = Path(git_dir) / "irs-reviewer"  # not `irs-review`: that is the old name of the approve-plans flag
    changed, before = folder / f"{session}.changed", folder / f"{session}-{data.get('agent_id', '')}.json"
    if event == "PreToolUse":
        if changed.exists():
            print(f"The reviewer changed the repo, so this run is not clean. No push and no PR. Changed: {changed.read_text()}", file=sys.stderr)
            return 2
    elif event == "SubagentStart":
        folder.mkdir(exist_ok=True)
        before.write_text(json.dumps(state(cwd)))
    elif event == "SubagentStop" and before.exists():
        old, new = json.loads(before.read_text()), state(cwd)
        names = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
        if names:
            changed.write_text(", ".join(names))
    return 0


if __name__ == "__main__":
    sys.exit(main())
