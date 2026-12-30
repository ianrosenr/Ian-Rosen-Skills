"""PreToolUse hook (Bash, and the browser tools): the limits of the shipit agents. Exit code 2 blocks the tool call.

- An agent never pushes and never opens or merges a PR, also not with `gh api`.
- The agent that corrects a failed check reads logs of others. So it uses `gh` only to read (GH_OTHER), and writes nothing with `gh api`.
- An agent of the app (home/) can push a branch and open a PR, but it never merges: the owner has a button for it. IRS_HOME_CHAT marks each chat of the app, also one with the role of a skill.
- The agent of a work chat (IRS_NO_PUSH) does not push and opens no PR: work.py does that after a clean review, or when a change needs none.
- An agent that must not change a file (IRS_NO_EDIT: `never_edits` in rules/contracts.json) does not use an edit tool. The program sends each call of such a tool here. Each tool that is not the shell and not a browser tool counts.
- A chat of the app does not use GitHub in a browser. The browser of the owner is signed in, so a click there can merge, push or open a PR.
- It never skips a git hook (`--no-verify`, `git commit -n`): the pre-commit hook of the owner looks for secrets.
- A headless agent never sleeps longer than LONGEST in one command: after 5 minutes its context is not in the cache any more, and the next call pays for all of it again.
shipit starts each agent as its own headless session. Its IRS_ROLE says who it is.
build.py also compares the repo before and after each review.
shortcut: it reads the text of the command, so a script that pushes is not found. Use a container for a full limit.
shortcut: it reads the input of a browser call, so a link on another site that leads to GitHub is not found. When a chat must be safe from such a link, give the hook the address of the tab.
"""

import json
import os
import re
import sys

AGENTS = {"implementer", "reviewer", "learn", "planner", "quick-agent", "research-agent", "owner-guide", "conflict-agent", "check-agent"}  # each headless role in rules/contracts.json
HOME = "home"  # the lead agent and the chats of the app
SHELL = "Bash"  # the name that each program gives its shell tool in a hook
BROWSER = "mcp__"  # a tool of an MCP server. The only ones that come here are the browser tools (hooks/hooks.json)
GITHUB = re.compile(r"(?i)github\.(?:com|dev)\b")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?^\s*\2\s*$", re.S | re.M)
OPTIONS = r"(?:\s+-\S+(?:\s+[^\s;&|]+)??)*"
QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", re.S)
SEPARATORS = re.compile(r"[;&|\n]")  # they end a command, but not in a quoted text
GIT = r"(?:^|[;&|(]|\$\()\s*(?:\w+=\S*\s+)*git" + OPTIONS
# git takes each unique start of a long option. In a group of short ones, `n` counts only after options that take no value: `-mnew` is a message.
SKIP_HOOKS = re.compile(rf"{GIT}\s+(?:[a-z-]+\b[^;&|\n]*\s--no-veri\w*|commit\b[^;&|\n]*\s-[aeiopqsvz]*n\w*(?=[\s;&|)]|$))", re.M)
PUBLISH = re.compile(rf"(?:^|[;&|(]|\$\()\s*(?:\w+=\S*\s+)*(?:git{OPTIONS}\s+push|gh\s+pr\s+(?:create|merge))\b", re.M)

LONGEST = 240  # seconds
SLEEP = re.compile(r"(?:^|[;&|(]|\bdo\b|\bthen\b)\s*sleep\s+(\d+(?:\.\d+)?)([smhd]?)\b", re.M)

ARGS = r"(?:[^;&|\n]|&(?=[\w.%\[\]-]+=))*"  # the words of one command. `&name=` is a part of an address, also with no quotes
MERGE = re.compile(rf"\bgh\s+pr{OPTIONS}\s+merge\b|\bgh\s+api\b{ARGS}(?:/merge\b|mergePullRequest|enablePullRequestAutoMerge)")
# `-i` takes no value, so it can stand in one group with a flag that writes: `-iXDELETE`
API_WRITE = re.compile(rf"\bgh\s+api\b{ARGS}\s[\"']?(?:(?:-i*X|--method)[\"']?[\s=]*[\"']?(?!GET\b)\w+|-i*[fF]|--field|--raw-field|--input)")
# each `gh` command that is not one of these reads
GH_OTHER = re.compile(r"\bgh[ \t]+(?=[\w\"'$-])(?!(?:api|run[ \t]+(?:view|list|watch)|pr[ \t]+(?:view|checks|diff|list))(?![\w-]))")
PUSH_MAIN = re.compile(rf"{GIT}\s+push\b[^;&|\n]*[\s:/](?:main|master)(?=[\s;&|)]|$)", re.M)


def unbroken(command):
    """The command as the shell reads it: no heredoc, and a line that ends with a backslash continues on the next one."""
    return HEREDOC.sub("", command).replace("\\\n", "")


def found(pattern, command):
    """True when pattern is in the command, also in a quoted text. The second search hides the ends of a command that a quoted text holds, for example `&` in an address."""
    return bool(pattern.search(command) or pattern.search(QUOTED.sub(lambda q: SEPARATORS.sub("_", q[0]), command)))


def merges(command):
    """True when the command merges a PR, also in a quoted text (`bash -c "..."`), or pushes to main. A quoted text does not count for a push."""
    command = unbroken(command)
    return found(MERGE, command) or bool(PUSH_MAIN.search(QUOTED.sub("''", command)))


def publishes(command):
    """True when the command pushes, or opens or merges a PR. The text of a heredoc is file content, so it does not count."""
    return bool(PUBLISH.search(HEREDOC.sub("", command)))


def skips_hooks(command):
    """True when a git command skips the hooks of the repo. A quoted text (a commit message) does not count."""
    return bool(SKIP_HOOKS.search(QUOTED.sub("''", HEREDOC.sub("", command)).replace("\\\n", " ")))


def sleeps_long(command):
    """True when one `sleep` of the command is longer than LONGEST. A quoted text and a heredoc do not count."""
    return any(float(n) * {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}[unit] > LONGEST for n, unit in SLEEP.findall(QUOTED.sub("''", HEREDOC.sub("", command))))


def main() -> int:
    data = json.load(sys.stdin)
    agent = os.environ.get("IRS_ROLE", "")
    chat = agent == HOME or bool(os.environ.get("IRS_HOME_CHAT"))  # a chat of the app: the chat of a planning session has the role of its skill
    tool = data.get("tool_name", SHELL)
    if tool.startswith(BROWSER):
        if chat and GITHUB.search(json.dumps(data.get("tool_input"))):
            print("No chat uses GitHub in a browser: only the owner merges. Read with `gh`. A change that only the GitHub site can make: ask the owner to do it.", file=sys.stderr)
            return 2
        return 0
    if tool != SHELL:  # an edit tool: its input is file content, not a command
        if os.environ.get("IRS_NO_EDIT"):
            print(f"{agent} never changes a file of the repo. Give your result in your answer. A file that your rules tell you to write: write it with a shell command.", file=sys.stderr)
            return 2
        return 0
    command = data.get("tool_input", {}).get("command", "")
    if chat and merges(command):
        print("Only the owner merges. Tell the owner to press Merge on the card of the PR.", file=sys.stderr)
        return 2
    if agent not in AGENTS and not chat:
        return 0
    if agent in AGENTS and merges(command):
        print(f"{agent} never merges a PR and never pushes to main: only the owner merges.", file=sys.stderr)
        return 2
    if agent == "check-agent" and found(API_WRITE, unbroken(command)):
        print(f"{agent} only reads with `gh api`.", file=sys.stderr)
        return 2
    if agent == "check-agent" and GH_OTHER.search(unbroken(command)):
        print(f"{agent} only reads with `gh`: `gh run view`, `gh run list`, `gh pr view`, `gh pr checks`, `gh pr diff` and `gh api`.", file=sys.stderr)
        return 2
    if skips_hooks(command):
        print(f"{agent} never skips a git hook. Commit with no `--no-verify` and no `-n`. The hook finds a problem -> correct it, or return `failing` with its message.", file=sys.stderr)
        return 2
    if agent == HOME and os.environ.get("IRS_NO_PUSH") and publishes(command):
        print("A work chat never pushes and never opens a PR. Start the build with `act.py build`: it does both after the checks of the build.", file=sys.stderr)
        return 2
    if agent not in AGENTS:  # a chat: the owner reads it, and a planning session pushes its plan branch
        return 0
    if sleeps_long(command):
        print(f"{agent} never sleeps longer than {LONGEST} seconds in one command. Do other work of your task first. Nothing else to do -> wait again, at most {LONGEST} seconds each time.", file=sys.stderr)
        return 2
    if publishes(command):
        print(f"{agent} never pushes and never opens or merges a PR: shipit does that after the review.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
