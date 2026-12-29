"""Makes the start command of an agent from its contract: rules/contracts.json has the model, the tools, the limits and the text of each mode.

The measurements are in docs/token-management.md, "Context per role".
"""

import json
import os
from pathlib import Path

import providers

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "rules" / "complete"
MODES = json.loads((ROOT / "rules" / "contracts.json").read_text())["modes"]
USER_FILE = str(Path.home() / ".claude" / "CLAUDE.md")
USER_RULES = str(Path.home() / ".claude" / "rules" / "**")
# Instruction files that a headless session does not load. Its prompt holds the project rules that it needs.
EXCLUDED_FILES = [USER_FILE, USER_RULES, "**/CLAUDE.md", "**/AGENTS.md"]
# Nobody talks to a headless session, so it does not load the notes about the user.
# `claude -p` stops a subagent that runs in the background after 10 minutes of waiting, and its work is lost. One hour instead.
HEADLESS_ENV = {
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS": "1",  # its rules say what it does with git
    "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "3600000",
    "FORCE_PROMPT_CACHING_5M": "1",  # docs/token-management.md
}
# git gets a push address that does not exist, so `git push` fails, also from a script that hooks/agent_guard.py cannot read.
# shipit itself pushes with its own environment. The hook reads IRS_NO_PUSH.
NO_PUSH_ENV = {"IRS_NO_PUSH": "1", "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "remote.origin.pushurl", "GIT_CONFIG_VALUE_0": "/an-agent-never-pushes-shipit-does"}
SYSTEM_PROMPT = {"replace": "--system-prompt-file", "append": "--append-system-prompt-file"}


def session_env(mode):
    """The environment of a session. The hooks read IRS_ROLE and IRS_NO_PUSH."""
    c = MODES[mode]
    return {**os.environ, "IRS_ROLE": c["role"], "CLAUDE_CODE_AUTO_CONNECT_IDE": "false", **(HEADLESS_ENV if c["start"] == "headless" else {}),
            **(NO_PUSH_ENV if c["start"] == "headless" or c.get("never_pushes") else {})}


def rules_text(mode, added=()):
    """The rules of a mode, with the texts that count for this item at the end."""
    if unknown := set(added) - set(MODES[mode].get("added", {})):
        raise ValueError(f"{mode} has no text {unknown}")
    return "\n".join((RULES / f"{name}.md").read_text() for name in (mode, *added))


def claude_args(mode, rules_file=None, model=""):
    """The claude options of a mode. model: the owner chose another one than the contract has. Without the Skill tool, Claude Code also leaves out the skill list."""
    c = MODES[mode]
    args = ["--no-chrome", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--tools", ",".join(c["tools"])]
    if model := model or ("level" in c and providers.model(c["level"], "claude")):  # a typed skill names its model in its SKILL.md
        args += ["--model", model]
    if rules_file:
        args += [SYSTEM_PROMPT[c["rules"]], str(rules_file)]
    if c["start"] == "headless":
        args += ["--max-budget-usd", str(c["budget_usd"]), "--settings", json.dumps({"claudeMdExcludes": EXCLUDED_FILES})]
    return args
