"""The messages that a build writes in its chat before its end: one for each major step, and one when nothing moves for some time.

All have the role `event`, so an open question of the chat stays open, and no agent runs for them.
The record of the chat keeps what it got, so each message comes one time for each build, also after `continue` and after a new start of the app.
"""

import re
import subprocess
from pathlib import Path

import build_wait
from build_line import GITHUB
from item_steps import checks_result, review_result, security_result
from progress import newest

QUIET = 15  # minutes with no progress before the chat gets a message
REVIEW = "The code is written. The first review starts."
SAID = re.compile(r"(?:review-(\d+)|security-\d+): (clean|findings|the checks of the repo pass|the checks of the repo failed)")
REASONS = {build_wait.RUN: "The tests run.", build_wait.OURS: "The build waits for the tests of another chat.", build_wait.OTHER: "The build waits for other tests.", GITHUB: "The build waits for the checks of GitHub."}


def message(line):
    """(its key, its text) for a line of steps.log, or None. A repeated line has the same key."""
    if not (m := SAID.fullmatch(line)):
        return None
    k, said = int(m[1] or 0), m[2]
    if said.startswith("the checks"):
        return f"checks-{k}", checks_result(said.endswith("pass"))
    text = review_result(k, said) if k else security_result(said)
    return (f"result-{k}", text) if text else None


def steps(chats, chat, lines):
    """Write each major step of the lines that the chat does not have yet."""
    told = list(chats.all[chat].get("told", []))
    for line in lines:
        found = [("review", REVIEW)] if line.startswith("review-1: ") else []
        for key, text in [*found, *filter(None, [message(line)])]:
            if key not in told:
                chats.entry(chat, "event", text)
                told.append(key)
                chats.update(chat, told=list(told))


def progress_since(folder, since, chats, runs=()):
    """The time of the newest action of an agent or commit after `since`, else `since`. A wait is neither. runs: the run folders of the build, where some providers keep their actions."""
    sessions = {x for c in list(chats.all.values()) for x in (c["session"], *c.get("old", []))}  # of the agents that talk in a chat
    commit = subprocess.run(["git", "log", "-1", "--format=%ct"], cwd=folder, capture_output=True, text=True).stdout.strip()
    return max([since, int(commit or 0), *(a["at"] for a in newest(folder, since, sessions, runs))])


def quiet(chats, chat, build, folder, now):
    """The record of the build, after one message for a stop of QUIET minutes. New progress allows one new message."""
    if now - build["moved"] < QUIET * 60:  # the sessions are read only when the time is over
        return build
    if (moved := progress_since(folder, build["moved"], chats, [Path(build["place"])])) > build["moved"]:
        return {**build, "moved": moved, "quiet": False}
    if not build.get("quiet"):
        reason = REASONS.get(build["wait"] or build["name"], "")
        chats.entry(chat, "event", f"No progress for {QUIET} minutes. {reason}".strip())
    return {**build, "quiet": True}
