"""The terminals of the window: open, close, the output for the windows, and if one of them has work.

No input and no output goes to a file, a log, an agent or a chat.
"""

import base64
import secrets
import subprocess
import threading
import time

from pty_processes import table
from pty_session import PART, Session


class Terminals:
    """tell: gets the list when it changes."""

    def __init__(self, tell):
        self.all, self.tell, self.changed, self.opened = {}, tell, threading.Condition(), {}  # opened: name of a repo -> how many
        self.lock, self.stopped = threading.Lock(), False

    def list(self):
        with self.changed:
            return [{"id": key, "title": t.title, "repo": t.repo, "ended": t.ended} for key, t in self.all.items()]

    def said(self):
        self.tell(self.list())

    def open(self, folder, repo, cols=80, rows=24, command=None):
        """A new terminal in this folder. command: the program and its arguments, or None for the login shell. Returns its id."""
        with self.lock:
            if self.stopped:
                raise ValueError("The app stops now")
            session = Session(folder, command, cols, rows, self.changed, self.said)
            with self.changed:
                self.opened[repo] = number = self.opened.get(repo, 0) + 1
                session.repo, session.title = repo, f"{repo} {number}"
                key = secrets.token_hex(4)
                self.all[key] = session
                self.changed.notify_all()
        self.said()
        return key

    def get(self, key):
        with self.changed:
            if key not in self.all:
                raise ValueError("This terminal is closed")
            return self.all[key]

    def close(self, key):
        with self.changed:
            session = self.all.pop(key, None)
        if session:
            session.close()
            self.said()

    def stop(self):
        """End each terminal. The app ends."""
        with self.lock:
            self.stopped = True
            with self.changed:
                sessions, self.all = list(self.all.values()), {}
            closing = [threading.Thread(target=s.close) for s in sessions]
            for thread in closing:
                thread.start()
            for thread in closing:
                thread.join()

    def busy(self):
        """True when a terminal has a live process besides its shell. Not known -> True."""
        return bool(self.running())

    def running(self):
        """The titles of the terminals that have a live process besides their shell. Not known -> all of them."""
        with self.changed:
            sessions = list(self.all.values())
        if not sessions:
            return []
        try:
            rows = table()
            return [s.title for s in sessions if s.busy(rows)]
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            return [s.title for s in sessions]

    def stream(self, at, quiet=15, gone=lambda: False):
        """The output of all terminals for one window, until gone() says that it closed. at: "id:position,..." of what the window has.
        None: no news for `quiet` seconds. A closed window must take no output: the next window would get it as old output, and drop keys."""
        at = {key: int(position) for key, _, position in (x.partition(":") for x in at.split(",") if x)}
        while True:
            with self.changed:
                events = [] if gone() else self.news(at)
                if not events:
                    self.changed.wait(quiet)
                    if gone():
                        return
                    events = self.news(at)
            if not events:
                yield None
                continue
            yield from events
            time.sleep(0.02)  # a flood of output then comes in large parts, at a speed that the page can draw

    def news(self, at):
        events = []
        for key, session in self.all.items():
            sent = 0  # a part has one size: after many new sizes, one turn sends many small parts
            while sent < PART and (part := session.part(at.get(key))):
                at[key], sent = part["at"], sent + len(part["data"])
                events.append({**part, "id": key, "data": base64.b64encode(part["data"]).decode()})
        return events
