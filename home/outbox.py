"""The messages that wait for the restart of the app. A file keeps them, so no message gets lost, also after a crash.

One item: {chat, role, text (all that the agent gets), entry (its id in the chat), images (names of files), sending}.
An item gets `sending` before the program gets it and goes away after that. So a crash in between never sends it two times.
"""

import threading
from pathlib import Path

from run_record import read_json, write_json


class Outbox:
    def __init__(self, file):
        self.file, self.lock = Path(file), threading.RLock()
        self.items = (read_json(self.file) or {}).get("items", [])

    def save(self):
        write_json(self.file, {"items": self.items})

    def add(self, chat, role, text, entry, images):
        with self.lock:
            self.items.append({"chat": chat, "role": role, "text": text, "entry": entry, "images": images})
            self.save()

    def has(self, chat):
        with self.lock:
            return any(x["chat"] == chat for x in self.items)

    def ids(self, chat):
        with self.lock:
            return [x["entry"] for x in self.items if x["chat"] == chat]

    def next(self):
        """The first items that go to the agent as one message: the same chat and the same role."""
        with self.lock:
            run = []
            for item in self.items:
                if run and (item["chat"], item["role"]) != (run[0]["chat"], run[0]["role"]):
                    break
                run.append(item)
            return run

    def mark(self, run):
        with self.lock:
            for item in run:
                item["sending"] = True
            self.save()

    def remove(self, run):
        with self.lock:
            self.items = [x for x in self.items if x not in run]
            self.save()

    def drop(self, chat):
        with self.lock:
            self.remove([x for x in self.items if x["chat"] == chat])

    def cut_off(self):
        """Take out the items that the app sent when it stopped."""
        with self.lock:
            found = [x for x in self.items if x.get("sending")]
            if found:
                self.remove(found)
            return found
