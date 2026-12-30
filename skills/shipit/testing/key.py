"""Makes the content key of a run: two runs with one key have the same files, command, tools and variables."""

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

VERSION = 1  # raise it when the parts of the key change
TOOLS = ("python3", "uv", "node", "pnpm", "git", "docker")
CHROME = "/Applications/Google Chrome.app/Contents/Info.plist"
# Variables that differ for each session or terminal, and that no test needs. A choice such as IRS_PROVIDER or CODEX_HOME is not in this list. Each other variable that differs gives another key: a needless run, never a wrong pass.
SESSION = re.compile(r"^(TMPDIR|PWD|OLDPWD|SHLVL|_|COLUMNS|LINES|SSH_AUTH_SOCK|SECURITYSESSIONID|WINDOWID|TERM_SESSION_ID|ITERM_SESSION_ID|TMUX(_PANE)?|XPC_.*|"
    r"CLAUDE_CODE_(SESSION_ID|SSE_PORT|MESSAGING_SOCKET|MESSAGING_TOKEN|CHILD_NOTES_DIR)|CLAUDE_PID|CODEX_THREAD_ID|IRS_TEST_RUN)$")


def git(top, *args, **env):
    return subprocess.run(["git", *args], cwd=top, env={**os.environ, **env}, check=True, capture_output=True).stdout.decode(errors="surrogateescape").strip()


def tree(top):
    """The hash of all tracked files and all new files that git does not ignore. It uses its own index and object folder, so the repo does not change."""
    common = Path(git(top, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    index = Path(git(top, "rev-parse", "--path-format=absolute", "--git-path", "index"))
    with tempfile.TemporaryDirectory() as d:
        if index.exists():
            shutil.copy2(index, f"{d}/index")  # git reads only files that changed after this index
        os.mkdir(f"{d}/objects")
        own = {"GIT_INDEX_FILE": f"{d}/index", "GIT_OBJECT_DIRECTORY": f"{d}/objects", "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(common / "objects")}
        git(top, "add", "-A", **own)
        return git(top, "write-tree", **own)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def env_files(top):
    """The hash of each `.env*` file that git ignores. The text is not kept."""
    names = git(top, "ls-files", "-o", "-i", "--exclude-standard", "-z", "--", ":(glob)**/.env*").split("\0")
    return {n: hashlib.sha256((Path(top) / n).read_bytes()).hexdigest() for n in names if n and (Path(top) / n).is_file()}


def tools(path):
    """Which programs a run uses: their real path, size and time. A new version changes one of these, and no program has to start."""
    found = {}
    for name in TOOLS:
        if program := shutil.which(name, path=path):
            at = Path(program).resolve().stat()
            found[name] = [str(Path(program).resolve()), at.st_size, at.st_mtime_ns]
    chrome = Path(CHROME)
    return {**found, "chrome": chrome.stat().st_mtime_ns if chrome.exists() else 0, "system": platform.platform()}


def of(top, folder, command, env):
    """top: the worktree. folder: where the command runs, from `top`. env: the variables of the run."""
    return digest({
        "version": VERSION, "repo": git(top, "rev-parse", "--path-format=absolute", "--git-common-dir"), "tree": tree(top), "env_files": env_files(top),
        "folder": folder, "command": command, "tools": tools(env.get("PATH")), "env": {k: v for k, v in env.items() if not SESSION.match(k)}})
