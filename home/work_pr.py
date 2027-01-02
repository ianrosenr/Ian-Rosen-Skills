"""The branch and the PR that a work chat works on. A hold (held.py) and the window (chats.py) use it. It never reads the title or the text of a chat."""

from functools import lru_cache
from pathlib import Path

import work_md
from run_record import read_json
from shell import Stop
from work import place

MODE = "home-work"


@lru_cache
def run_dir(folder: Path) -> Path:
    return place(folder)  # it asks git one time. The window asks for the PR of a chat often


def known(chat) -> tuple[str, int]:
    """(the branch that the work chat pushes, its PR or 0). instructions.md has the PR before the build writes state.json."""
    folder = Path(chat["cwd"])
    branch, number = folder.name, ""
    if folder.is_dir():
        run = run_dir(folder)
        state, work = read_json(run / "state.json") or {}, read_json(run / "work.json") or {}
        text = run / "instructions.md"
        branch = state.get("push") or work.get("push") or branch
        number = state.get("pr") or work.get("pr") or (work_md.pr(text.read_text()) if text.exists() else "")
    return branch, int(number) if number else 0


def number(chat) -> int:
    """The PR of a work chat for the window and the corrections. 0: another chat, no PR, or a folder or a file that the app cannot read."""
    if chat["mode"] != MODE or not (Path(chat["cwd"]) / ".git").exists():
        return 0
    try:
        return known(chat)[1]
    except (Stop, OSError, UnicodeError, ValueError):  # the window must show the other chats
        return 0
