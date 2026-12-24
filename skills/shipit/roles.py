"""What each role of the flow loads at session start: tools, MCP servers and instruction files.

The user starts a typed skill with its role's context:
    python3 roles.py <skill> [args]      (for example: python3 roles.py grill chunk 3)
`shipit` is not a role: `python3 roles.py shipit [args]` starts the script ship.py, with no Claude session.
wave.py uses the role `wave-implementme` for its headless planning sessions.
build.py uses the roles `implementer`, `reviewer` and `learn`. Their first instructions are in agents/implementer.md and agents/reviewer.md.
The measurements are in docs/token-management.md, "Context per role".
"""

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

FILES = ["Read", "Edit", "Write", "Bash"]
WEB = ["WebSearch", "WebFetch"]
ASK = ["AskUserQuestion"]
# A subagent gets only the tools that its parent session also has. So a role that starts a subagent
# lists the subagent's tools too: grill needs WEB for research.
TOOLS = {
    "grill": FILES + WEB + ASK + ["Agent"],
    "research": FILES + WEB + ASK,
    "architecture": FILES + WEB + ASK + ["Agent"],
    "ready": FILES + ASK,
    "implementme": FILES + ASK,
    "retro": FILES + ASK,
    "wave-implementme": FILES,
    "implementer": FILES,
    "reviewer": ["Read", "Bash"],  # no Edit and no Write: it changes no file of the repo
    "learn": ["Read", "Bash"],
}
AGENTS = {"implementer": "sonnet", "reviewer": "opus", "learn": "sonnet"}  # the agents of build.py and their models
USER_FILE = str(Path.home() / ".claude" / "CLAUDE.md")
USER_RULES = str(Path.home() / ".claude" / "rules" / "**")
# Instruction files that a headless session does not load. Its skill holds the rules it needs.
EXCLUDED_FILES = {
    "wave-implementme": [USER_FILE, USER_RULES],  # it keeps the project files: it copies their rules into IMPLEMENTME.md
    **{agent: [USER_FILE, USER_RULES, "**/CLAUDE.md", "**/AGENTS.md"] for agent in AGENTS},  # their instructions name the files that they read
}
# Nobody talks to a headless session, so it does not load the notes about the user.
# `claude -p` stops a subagent that runs in the background after 10 minutes of waiting, and its work is lost. One hour instead.
# sessions.SESSION_TIMEOUT still ends a session that hangs.
WAVE_ENV = {
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "3600000",
    "FORCE_PROMPT_CACHING_5M": "1",  # docs/token-management.md
    # git gets a push address that does not exist, so `git push` fails, also from a script that hooks/agent_guard.py cannot read.
    # shipit itself pushes with its own environment.
    "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "remote.origin.pushurl", "GIT_CONFIG_VALUE_0": "/an-agent-never-pushes-shipit-does",
}


PLUGINS = Path.home() / ".claude" / "plugins"
CLONE = PLUGINS / "marketplaces" / "irskills" / "skills" / "shipit" / "roles.py"  # a fixed path: the folder of the plugin has the version in its name


def start_command(folder, skill, *args):
    """What the owner types to start a skill in a folder. The short commands `shipit` and `irs` (docs/shipit.md) are used when this Mac has them."""
    name = "shipit" if skill == "shipit" else "irs"
    path = shutil.which(name)
    if path and b"irskills" in Path(path).read_bytes():  # not another program with this name
        words = [name] if skill == "shipit" else [name, skill]
    else:
        words = ["python3", str(CLONE if CLONE.exists() else Path(__file__).resolve()), skill]
    return f"cd {shlex.quote(str(folder))} && {shlex.join([*words, *args])}"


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
    return folder if r.stdout.strip() and (folder / "skills" / "shipit" / "ship.py").exists() else None


def session_env(role):
    """The environment of a role's session. hooks/role_session.py reads IRS_ROLE."""
    headless = role.startswith("wave-") or role in AGENTS
    return {**os.environ, "IRS_ROLE": role, "CLAUDE_CODE_AUTO_CONNECT_IDE": "false", **(WAVE_ENV if headless else {})}


def claude_args(role):
    """The claude options for a role. Without the Skill tool, Claude Code also leaves out the skill list."""
    args = ["--no-chrome", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--tools", ",".join(TOOLS[role])]
    if role in AGENTS:
        args += ["--model", AGENTS[role]]
    if role in ("implementer", "reviewer"):  # the system prompt of agents/<role>.md, as when a session started them as subagents
        args += ["--agent", f"irs:{role}"]
    if role in EXCLUDED_FILES:
        args += ["--settings", json.dumps({"claudeMdExcludes": EXCLUDED_FILES[role]})]
    return args


def main():
    typed = [*(r for r in TOOLS if not r.startswith("wave-") and r not in AGENTS), "shipit"]
    if len(sys.argv) < 2 or sys.argv[1] not in typed:
        sys.exit(f"usage: roles.py <{'|'.join(typed)}> [args]")
    role = sys.argv[1]
    print("Updating the irs skills...", flush=True)
    newest = update_plugin()
    if role == "shipit":
        script = (newest / "skills" / "shipit" if newest else Path(__file__).resolve().parent) / "ship.py"
        os.execv(sys.executable, [sys.executable, str(script), *sys.argv[2:]])
    # The prompt comes first: --mcp-config and --tools take all the words that follow them.
    os.execvpe("claude", ["claude", " ".join([f"/irs:{role}", *sys.argv[2:]]), *claude_args(role)], session_env(role))


if __name__ == "__main__":
    main()
