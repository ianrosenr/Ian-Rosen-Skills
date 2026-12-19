"""What each role of the flow loads at session start: tools, MCP servers and instruction files.

wave.py uses the `wave-` roles for its headless sessions. The user starts a typed skill with its role's context:
    python3 roles.py <skill> [args]      (for example: python3 roles.py grill chunk 3)
The implementer and reviewer set theirs in agents/implementer.md and agents/reviewer.md.
The measurements are in docs/token-management.md, "Context per role".
"""

import json
import os
import sys
from pathlib import Path

FILES = ["Read", "Edit", "Write", "Bash"]
WEB = ["WebSearch", "WebFetch"]
ASK = ["AskUserQuestion"]
# A subagent gets only the tools that its parent session also has. So a role that starts a subagent
# lists the subagent's tools too: shipit needs FILES for the implementer, grill needs WEB for research.
TOOLS = {
    "grill": FILES + WEB + ASK + ["Agent"],
    "research": FILES + WEB + ASK,
    "architecture": FILES + WEB + ASK + ["Agent"],
    "ready": FILES + ASK,
    "implementme": FILES + ASK,
    "shipit": FILES + ["Agent", "SendMessage"],
    "retro": FILES + ASK,
    "wave-implementme": FILES,
    "wave-shipit": FILES + ["Agent", "SendMessage"],
}
USER_FILE = str(Path.home() / ".claude" / "CLAUDE.md")
# Instruction files that a headless session does not load. Its skill holds the rules it needs.
EXCLUDED_FILES = {
    "wave-implementme": [USER_FILE],  # it keeps the project files: it copies their rules into IMPLEMENTME.md
    "wave-shipit": [USER_FILE, "**/CLAUDE.md", "**/AGENTS.md"],
}
# Nobody talks to a headless session, so it does not load the notes about the user.
WAVE_ENV = {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}


def session_env(role):
    """The environment of a role's session. hooks/role_session.py reads IRS_ROLE."""
    return {**os.environ, "IRS_ROLE": role, **(WAVE_ENV if role.startswith("wave-") else {})}


def claude_args(role):
    """The claude options for a role. Without the Skill tool, Claude Code also leaves out the skill list."""
    args = ["--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--tools", ",".join(TOOLS[role])]
    if role in EXCLUDED_FILES:
        args += ["--settings", json.dumps({"claudeMdExcludes": EXCLUDED_FILES[role]})]
    return args


def main():
    typed = [r for r in TOOLS if not r.startswith("wave-")]
    if len(sys.argv) < 2 or sys.argv[1] not in typed:
        sys.exit(f"usage: roles.py <{'|'.join(typed)}> [args]")
    role = sys.argv[1]
    # The prompt comes first: --mcp-config and --tools take all the words that follow them.
    os.execvpe("claude", ["claude", " ".join([f"/irs:{role}", *sys.argv[2:]]), *claude_args(role)], session_env(role))


if __name__ == "__main__":
    main()
