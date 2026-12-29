"""Finds the Claude and Codex programs of the owner, says how to start them, and which one the owner chose.

The app never reads or keeps a login. It starts the installed program, and that program owns its login.
This logic follows Infinitary (claudeCli.ts, codexCli.ts), MIT: LICENSE-infinitary.
"""

import os
import shutil
from pathlib import Path

import providers

FOLDERS = ("~/.local/bin", "~/.claude/local", "/opt/homebrew/bin", "/usr/local/bin", "~/.volta/bin", "~/.npm-global/bin")
NAMES = {"claude": "Claude", "codex": "Codex"}  # the providers that the app has a client for (claude_client.py, codex_client.py)
# A key or another address in the shell of the owner would replace the login, and could give a bill.
OTHER_LOGINS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_OAUTH_REFRESH_TOKEN", "OPENAI_API_KEY", "CODEX_API_KEY")
# The app can start from a Claude Code terminal. Its marks must not reach a new session.
MARKS = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_CHILD_SESSION")


def find(name):
    """The path of the program, or None."""
    return shutil.which(name) or shutil.which(name, path=os.pathsep.join(str(Path(f).expanduser()) for f in FOLDERS))


def chosen():
    """The provider of each new chat: the choice of the owner (skills/shipit/providers.py). A name that the app cannot start counts as no choice."""
    try:
        name = providers.current()
    except ValueError:
        name = ""
    return name if name in NAMES else providers.TABLE["default"]


def clean_env(env=None):
    return {k: v for k, v in (os.environ if env is None else env).items() if k not in OTHER_LOGINS + MARKS}
