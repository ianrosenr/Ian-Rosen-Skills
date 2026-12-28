"""The models that each chat can use. The installed programs give the list, with the login of the owner: no model call, no use of the plan.

- Claude: the answer to `initialize`. A model with no auto mode is not on the list: Claude Code would then ask the owner about each command.
- Codex: `model/list`, and `config/read` for the default model of the owner.
"""

import threading
import time

from usage import CLAUDE, CODEX, answer

EVERY, AGAIN = 3600, 60  # seconds until the next read, and after a failure


def claude(folder):
    said = answer("claude", CLAUDE, [{"type": "control_request", "request_id": "start", "request": {"subtype": "initialize", "hooks": None}}], folder, lambda m: m.get("type") == "control_response")
    found = [m for m in said["response"]["response"]["models"] if m["value"] != "default" and m.get("supportsAutoMode")]
    return {"list": [{"id": m["value"], "real": m["resolvedModel"], "name": m["displayName"]} for m in found], "default": ""}  # rules/contracts.json has the default


def codex(folder):
    said = {}

    def both(m):
        if m.get("id") in (2, 3):
            said[m["id"]] = m["result"]
        return len(said) == 2

    answer("codex", ["app-server", "--listen", "stdio://"], [*CODEX[:2], {"id": 2, "method": "model/list", "params": {}}, {"id": 3, "method": "config/read", "params": {}}], folder, both)
    found = [m for m in said[2]["data"] if not m["hidden"]]
    return {"list": [{"id": m["model"], "real": m["model"], "name": m["displayName"]} for m in found],
            "default": said[3]["config"].get("model") or next((m["model"] for m in found if m["isDefault"]), "")}


READ = {"claude": claude, "codex": codex}


class Models:
    """changed: called after a read that gives another list."""

    def __init__(self, folder, changed):
        self.folder, self.changed, self.all, self.next = folder, changed, {}, {}
        self.logins = {}  # name -> how many times the login changed

    def about(self, name):
        return self.all.get(name) or {"list": [], "default": ""}

    def knows(self, name, model):
        return any(m["id"] == model for m in self.about(name)["list"])

    def real(self, name, model):
        """The name that the program reports for a model of the list."""
        return next((m["real"] for m in self.about(name)["list"] if m["id"] == model), model)

    def look(self, names):
        """Start a read for each program whose time came. It does not wait for the answer."""
        for name in names:
            if time.time() >= self.next.get(name, 0):
                self.next[name] = time.time() + EVERY
                threading.Thread(target=self.read, args=(name,), daemon=True).start()

    def read(self, name):
        login = self.logins.get(name, 0)
        try:
            found = READ[name](self.folder)
        except Exception:  # signed out, no network, or an answer with another shape. The last list stays
            self.next[name] = time.time() + AGAIN
            return
        if login != self.logins.get(name, 0):
            return  # the list of the old login
        if found != self.all.get(name):
            self.all[name] = found
            self.changed()

    def forget(self, name):
        """Another login can have other models."""
        self.logins[name] = self.logins.get(name, 0) + 1
        self.all.pop(name, None)
        self.next.pop(name, None)
