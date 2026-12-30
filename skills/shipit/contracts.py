"""The contract of each agent: rules/contracts.json has the level, the tools, the limits and the text of each mode. The adapter of a provider (provider_<name>.py) makes the start command from it."""

import json
import os
from pathlib import Path

import providers

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "rules" / "complete"
MODES = json.loads((ROOT / "rules" / "contracts.json").read_text())["modes"]
# git gets a push address that does not exist, so `git push` fails, also from a script that hooks/agent_guard.py cannot read.
# shipit itself pushes with its own environment. The hook reads IRS_NO_PUSH.
NO_PUSH_ENV = {"IRS_NO_PUSH": "1", "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "remote.origin.pushurl", "GIT_CONFIG_VALUE_0": "/an-agent-never-pushes-shipit-does"}
OLD_NAMES = {"claude_args": "args", "USER_FILE": "USER_FILE", "USER_RULES": "USER_RULES", "EXCLUDED_FILES": "EXCLUDED_FILES", "HEADLESS_ENV": "HEADLESS_ENV", "SYSTEM_PROMPT": "SYSTEM_PROMPT"}


def session_env(mode, provider=None):
    """The environment of a session. The hooks read IRS_ROLE, IRS_NO_PUSH and IRS_NO_EDIT. browser.py reads IRS_UNATTENDED: no owner is in the session. provider: the one that runs the session, when it is not the chosen one."""
    c = MODES[mode]
    return {**os.environ, "IRS_ROLE": c["role"], **providers.adapter(provider).env(mode), **(NO_PUSH_ENV if c["start"] == "headless" or c.get("never_pushes") else {}),
            **({"IRS_NO_EDIT": "1"} if c.get("never_edits") else {}),
            **({"IRS_UNATTENDED": "1"} if c["start"] == "headless" else {})}


def rules_text(mode, added=()):
    """The rules of a mode, with the texts that count for this item at the end."""
    if unknown := set(added) - set(MODES[mode].get("added", {})):
        raise ValueError(f"{mode} has no text {unknown}")
    return "\n".join((RULES / f"{name}.md").read_text() for name in (mode, *added))


def __getattr__(name):
    """The names that were here before each provider had its own file. home/ still imports them."""
    if name in OLD_NAMES:
        import provider_claude
        return getattr(provider_claude, OLD_NAMES[name])
    raise AttributeError(name)
