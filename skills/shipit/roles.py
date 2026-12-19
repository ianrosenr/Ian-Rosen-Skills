"""What each role of the flow loads at session start: tools, MCP servers and instruction files.

wave.py uses the `wave-` roles for its headless sessions. The user starts a typed skill with its role's context:
    python3 roles.py <skill> [args]      (for example: python3 roles.py grill chunk 3)
The implementer and reviewer set theirs in agents/implementer.md and agents/reviewer.md.
The measurements are in docs/token-management.md, "Context per role".
"""

import json
import os
import subprocess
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
# `claude -p` stops a subagent that runs in the background after 10 minutes of waiting, and its work is lost. One hour instead.
# wave.SESSION_TIMEOUT still ends a session that hangs.
WAVE_ENV = {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "3600000"}
# The advisor (a second model that a session asks) corrected each checked plan, so planning keeps it. In 38 builds it took
# 0.9 minutes for each build, and no finding came from it.
BUILD_ENV = {"CLAUDE_CODE_DISABLE_ADVISOR_TOOL": "1"}


PLUGINS = Path.home() / ".claude" / "plugins"


def update_plugin(cwd=None):
    """Install the newest skills, then return their folder, or None. Claude Code updates only after a session loaded its skills.

    A project has its own installed version, so update both scopes. No network -> keep the installed version.
    """
    for args in (["marketplace", "update", "irskills"], ["update", "irs@irskills", "--scope", "user"], ["update", "irs@irskills", "--scope", "project"]):
        try:
            subprocess.run(["claude", "plugin", *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            return None
    r = subprocess.run(["git", "-C", str(PLUGINS / "marketplaces" / "irskills"), "rev-parse", "HEAD"], capture_output=True, text=True)
    folder = PLUGINS / "cache" / "irskills" / "irs" / r.stdout.strip()[:12]
    return folder if r.stdout.strip() and (folder / "skills" / "shipit" / "wave.py").exists() else None


def session_env(role):
    """The environment of a role's session. hooks/role_session.py reads IRS_ROLE."""
    return {**os.environ, "IRS_ROLE": role, **(WAVE_ENV if role.startswith("wave-") else {}), **(BUILD_ENV if role == "wave-shipit" else {})}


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
    print("Updating the irs skills...", flush=True)
    update_plugin()
    # The prompt comes first: --mcp-config and --tools take all the words that follow them.
    os.execvpe("claude", ["claude", " ".join([f"/irs:{role}", *sys.argv[2:]]), *claude_args(role)], session_env(role))


if __name__ == "__main__":
    main()
