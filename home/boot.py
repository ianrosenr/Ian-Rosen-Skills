"""Starts the app from a copy of one version of the skills. launchd runs the copy of this file in the folder of the app.

These files are in app_folder(): a sibling of the folder of the app. No agent of a chat works there, so its sandbox cannot write them.
A version is a folder `versions/<id>` that no update changes. version.json says which one to start:
good: the last version that started correctly. next: a new version that gets TRIES starts. bad: the versions that do not start.
failed: the newest of them, until a newer version starts correctly.
live: the version that started last, and the time of its first start (versions.py).
This file imports nothing of the repo, so it also works when a new version has an error in one of its files.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

FOLDER = Path(os.environ.get("IRS_HOME_FOLDER") or Path.home() / ".claude" / "shipit" / "home")
TRIES = 2  # starts of a new version. One is not enough: the Mac can go off during a start
LEFT_OUT = shutil.ignore_patterns(".git", ".claude", ".venv", ".*cache*", "__pycache__", "node_modules", "tests")


def app_folder(folder):
    """Where the versions of the app are, for the folder of the app."""
    return Path(f"{folder}-app")


def ident(source):
    """The name of the version of a folder of the skills: its commit, or its own name (the plugin cache of a program has the commit there)."""
    if (Path(source) / ".git").exists():
        r = subprocess.run(["git", "-C", str(source), "rev-parse", "--short=12", "HEAD"], capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout.strip()
    return Path(source).resolve().name


def copy(folder, source):
    """Copy a version into the folder of the app, one time. Return its id."""
    name = ident(source)
    target = folder / "versions" / name
    if target.is_symlink():  # the name of a deleted copy (versions.py, prune). This version is back, and it needs its own files
        target.unlink()
    if not target.is_dir():
        part = folder / "versions" / f".{name}.part"
        shutil.rmtree(part, ignore_errors=True)
        shutil.copytree(source, part, ignore=LEFT_OUT)
        part.rename(target)
    return name


def read(folder):
    try:
        found = json.loads((folder / "version.json").read_text())
    except (OSError, ValueError):
        found = {}
    return {"good": "", "next": "", "tries": 0, "bad": [], "failed": "", "live": ["", 0], **found}


def write(folder, state):
    part = folder / "version.part"
    part.write_text(json.dumps(state, indent=1))
    part.replace(folder / "version.json")


def pick(folder):
    """The id of the version to start now."""
    state = read(folder)
    if state["next"]:
        if state["tries"] < TRIES and (folder / "versions" / state["next"]).is_dir():
            state["tries"] += 1
            write(folder, state)
            return state["next"]
        state.update(bad=[*state["bad"], state["next"]], failed=state["next"], next="", tries=0)
        write(folder, state)
    if state["good"] and (folder / "versions" / state["good"]).is_dir():
        return state["good"]
    name = copy(folder, Path(__file__).resolve().parents[1])  # the first start: the version of this file
    write(folder, {**state, "next": name, "tries": 1, "bad": [x for x in state["bad"] if x != name]})
    return name


def main():
    app = app_folder(FOLDER)
    app.mkdir(mode=0o700, parents=True, exist_ok=True)
    (app / "versions").mkdir(exist_ok=True)
    name = pick(app)
    os.execve(sys.executable, [sys.executable, str(app / "versions" / name / "home" / "home.py"), "--service"],
              {**os.environ, "IRS_HOME_VERSION": name, "IRS_HOME_FOLDER": str(FOLDER)})


if __name__ == "__main__":
    main()
