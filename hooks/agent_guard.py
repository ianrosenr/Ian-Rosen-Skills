"""PreToolUse hook (Bash): the limits of the shipit agents. Exit code 2 blocks the tool call.

- An agent never pushes and never opens or merges a PR.
- It never skips a git hook (`--no-verify`, `git commit -n`): the pre-commit hook of the owner looks for secrets.
shipit starts each agent as its own headless session. Its IRS_ROLE says who it is.
build.py also compares the repo before and after each review.
shortcut: it reads the text of the command, so a script that pushes is not found. Use a container for a full limit.
"""

import json
import os
import re
import sys

AGENTS = {"irs:implementer", "irs:reviewer", "irs:learn", "irs:wave-implementme"}  # each headless role of roles.py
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


def main() -> int:
    data = json.load(sys.stdin)
    agent = data.get("agent_type") or f"irs:{os.environ.get('IRS_ROLE', '')}"
    if agent not in AGENTS:
        return 0
    command = data.get("tool_input", {}).get("command", "")
    if skips_hooks(command):
        print(f"{agent} never skips a git hook. Commit with no `--no-verify` and no `-n`. The hook finds a problem -> correct it, or return `failing` with its message.", file=sys.stderr)
        return 2
    if publishes(command):
        print(f"{agent} never pushes and never opens or merges a PR: shipit does that after the review.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
