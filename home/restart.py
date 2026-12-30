"""When the app can start again for a new version, and what it does just before that. home: the Home of home.py.

A terminal program and an open question hold the restart, and then the chats work as usual.
With no such hold, each new message waits in a queue (outbox.py), and the restart comes when the answers and the short steps end.
"""

import time

ENDED = "The new version of the app started. The restart ended a command that worked in the background."


def holds(home):
    """What holds the restart for a long time, in words for the owner."""
    asks = [f"an open question in the chat “{c['title']}”" for c in home.chats.list() if c["asks"]]
    return asks + [f"a program in the terminal “{title}”" for title in home.terminals.running()]


def queues(home):
    """True when a new message waits in the queue."""
    return bool(home.chats.closing or home.versions.pending and not holds(home))


def ends_soon(home):
    """What ends by itself, and the restart waits for it."""
    answers = [f"the answer in the chat “{home.chats.all[c]['title']}”" for c in home.chats.answering() if c in home.chats.all]
    steps = (("a merge of a plan PR", home.merges.active() or home.sessions.running), ("a check mark in plan.md", home.ticks), ("a sign-in", home.logins.running),
             ("the start of a correction of a PR", home.conflicts.starting()), ("the end of a run of shipit", home.runs.finishing),
             ("a message for the lead agent", home.events_pending), ("the stop of a build", home.builds.stopping), ("a step of the app", home.posts))
    return answers + [name for name, now in steps if now]


def waits(home):
    return holds(home) + ends_soon(home)


def facts(home):
    """For the window."""
    v = home.versions
    return {"running": v.running, "since": v.since, "page": home.page_version, "pending": v.pending, "failed": v.failed, "waits": waits(home) if v.pending else [], "queues": queues(home)}


def decide(home):
    """True when the app starts again now. From then on each message waits in the queue."""
    if not home.versions.pending:
        return False
    with home.chats.lock, home.step_lock:
        if waits(home):
            return False
        home.chats.closing = True
    return True


def prepare(home):
    """The restart comes: wait for the last requests, and write what the restart ends."""
    home.builds.lock.acquire(timeout=30)  # never released: no build changes its record from here
    end = time.monotonic() + 30
    while (home.posts or home.events_pending or home.runs.finishing) and time.monotonic() < end:  # a message that goes into the queue now
        time.sleep(0.05)
    for chat in home.chats.background():
        home.chats.entry(chat, "note", ENDED)
