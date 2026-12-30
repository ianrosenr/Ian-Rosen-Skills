"""Which provider runs new work now, and which provider is full. It keeps the last answer, so no caller waits.

skills/shipit/providers.py decides it. With `auto`, that reading starts the programs of the providers when its numbers are old, and it can wait up to one minute for a file lock.
So read() runs only in a thread (look()), and each other function here gives the last answer at once.
"""

import threading
import time

import providers
import usage_limits
from contracts import MODES
from programs import NAMES

LEVELS = {c["level"]: mode for mode, c in MODES.items() if c.get("level")}  # one mode for each level: providers.resolve() decides for a mode
FULL = 100  # percent of a usage limit


def choice():
    """What the owner chose: the name of a provider, or `auto`. A name that the app cannot start counts as no choice."""
    try:
        name = providers.choice()
    except ValueError:
        name = providers.AUTO
    return name if name in NAMES else providers.AUTO


def at(seconds):
    """A time for the owner."""
    return time.strftime("%H:%M" if seconds - time.time() < 20 * 3600 else "%A %H:%M", time.localtime(seconds))


def level_of(mode):
    return MODES.get(mode, {}).get("level") or "standard"  # a typed skill has no level


class Chosen:
    """changed: called with no value when the answer is another one."""

    def __init__(self, changed=lambda: None):
        self.changed, self.busy = changed, threading.Lock()
        first = choice()
        self.last = {"choice": first, "new": {level: (first if first != providers.AUTO else providers.TABLE["default"], "") for level in LEVELS}, "next": {}, "use": {}}

    def look(self):
        """Start a read when none runs. It does not wait for the answer."""
        if self.busy.acquire(blocking=False):
            threading.Thread(target=self.read, args=(True,), daemon=True).start()

    def read(self, locked=False):
        """Ask providers.py now. This can wait: call it in a thread. One read at a time, so an old answer never replaces a newer one."""
        if not locked:
            self.busy.acquire()
        try:
            new = {}
            for level, mode in LEVELS.items():
                name, _, why = providers.resolve(mode)
                new[level] = (name, why) if name in NAMES else (providers.TABLE["default"], "")
            after = {level: {p: providers.resolve(mode, None, (p,))[0] for p in NAMES} for level, mode in LEVELS.items()}  # who takes the work of a provider that is full
            now = {"choice": choice(), "new": new, "next": after, "use": {p: usage_limits.about(p) for p in NAMES if p in providers.PROVIDERS}}
        except (ValueError, OSError):  # a choice that shipit does not know, or a file that cannot be read: the last answer stays
            now = {**self.last, "choice": choice()}
        try:
            if now != self.last:
                self.last = now
                self.changed()
        finally:
            self.busy.release()

    def took(self):
        """The choice can be another one now, here or in a terminal. The part of the answer that needs no reading is right at once."""
        name = choice()
        if name != self.last["choice"]:
            self.last = {**self.last, "choice": name, **({} if name == providers.AUTO else {"new": {level: (name, "") for level in LEVELS}})}
            self.changed()
        self.look()

    def auto(self):
        return self.last["choice"] == providers.AUTO

    def new(self, mode="home-chat"):
        """The provider of a new session of this mode."""
        return self.last["new"][level_of(mode)][0]

    def why(self, mode="home-chat"):
        """Why a new session of this mode does not run on the first provider, or ""."""
        return self.last["new"][level_of(mode)][1]

    def after(self, provider, mode):
        """The provider that takes a session of this mode when `provider` is full. None: no other one can run."""
        name = self.last["next"].get(level_of(mode), {}).get(provider)
        return name if name in NAMES and not self.stopped(name, providers.model(level_of(mode), name)) else None

    def full(self, provider, model):
        """True when the usage limit of a provider is reached for this model, as far as the last answer knows."""
        return (usage_limits.used(self.last["use"].get(provider) or {}, model) or 0) >= FULL

    def stopped(self, provider, model):
        """Why a provider cannot run a session with this model now, as far as the last answer knows. "": it can."""
        if not (self.last["use"].get(provider) or {"ready": True})["ready"]:
            return "is not installed or not signed in"
        return "reached its usage limit" if self.full(provider, model) else ""

    def free_at(self, provider, model):
        """When a full provider can run again, in seconds. 0: not known."""
        x = self.last["use"].get(provider) or {}
        return max(x.get("full_until", 0), usage_limits.ends(x, model))
