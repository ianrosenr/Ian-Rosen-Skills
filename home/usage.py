"""How much of their plans the owner used. The installed programs give the numbers, with their own login: no model call, no token of the plan.

The adapter of each provider reads them (`usage()` in skills/shipit/provider_<name>.py): shipit chooses the provider of a session with the same numbers.

Both ask a server that has its own request limit. So a read comes only every 5 minutes, and later after each failure.
The reads fail while the computer sleeps, so the waits start again after a real wake.
"""

import threading
import time

import provider_claude
import provider_codex
import providers
import usage_read
from programs import NAMES, clean_env, find

EVERY, MOST = 300, 3600  # seconds between two reads, and the longest wait after failures
SOON = 60  # a limit starts again -> read a little after that, but never earlier than this
TIMEOUT = 60
SLEPT, AWAKE = 60, 30  # seconds: a sleep this long counts, and the waits start again after this much awake time with no new one
# The reading itself is in skills/shipit (`usage()` in the adapter of each provider, usage_read.py), so shipit and the app share it. models.py uses these names.
CLAUDE, CODEX = provider_claude.USAGE_ARGS, provider_codex.USAGE_MESSAGES


def answer(name, args, messages, folder, wanted):
    """Start the program of the owner, send it the messages, and return the first line of its output that `wanted` accepts."""
    return usage_read.answer([find(name), *args], messages, folder, wanted, clean_env(), TIMEOUT)


def read(name, folder):
    """The limits of one provider, with the program and the login of the owner: [{name, percent, resets}]."""
    limits = providers.adapter(name).usage(folder, lambda options, messages, wanted: answer(name, options, messages, folder, wanted))
    return [{k: v for k, v in x.items() if k != "model"} for x in limits]


READ = {name: lambda folder, name=name: read(name, folder) for name in NAMES}


class Usage:
    """The last numbers of each provider: {limits, at, error}. limits is None before the first answer. changed: called with (name, error) after each read."""

    def __init__(self, folder, changed):
        self.folder, self.changed, self.all, self.lock = folder, changed, {}, threading.Lock()
        self.asleep, self.woke = time.time() - time.monotonic(), None  # woke: when the last sleep was seen, until the waits start again

    def about(self, name):
        x = self.all.get(name) or {}
        return {"limits": x.get("limits"), "at": x.get("at"), "error": x.get("error", "")}

    def look(self, names):
        """Start a read for each provider whose time came. It does not wait for the answer."""
        self.wake()
        for name in names:
            with self.lock:
                x = self.all.setdefault(name, {"next": 0, "fails": 0, "busy": False})
                if x["busy"] or time.time() < x["next"]:
                    continue
                x["busy"] = True
            threading.Thread(target=self.read, args=(name, x), daemon=True).start()

    def wake(self):
        """After a sleep, forget the failures and the waits. The numbers stay."""
        asleep, now = time.time() - time.monotonic(), time.monotonic()  # monotonic() stops during a sleep, so only a sleep makes `asleep` grow
        if asleep - self.asleep > SLEPT:
            self.woke = now  # a short wake before the next sleep starts the count again
        self.asleep = asleep
        if self.woke is None or now - self.woke < AWAKE:
            return
        self.woke = None
        with self.lock:
            for x in list(self.all.values()):
                x.update(next=0, fails=0, again=x["busy"])  # again: the read that runs now can be from before the network came back

    def read(self, name, x):
        try:
            limits, error = READ[name](self.folder), ""
        except Exception:  # signed out, no network, too many requests, or an answer with another shape. No number is better than a wrong one
            limits, error = None, f"{NAMES[name]} did not give the numbers."
        now = time.time()
        with self.lock:
            again = x.pop("again", False)
            if error and again:
                x.update(error=error, next=now + SOON)
            elif error:
                x["fails"] += 1
                x.update(error=error, next=now + min(EVERY * 2 ** x["fails"], MOST))
            else:
                resets = [r["resets"] + 5 for r in limits if r["resets"] and r["resets"] > now]
                x.update(limits=limits, at=now, error="", fails=0, next=max(now + SOON, min([now + EVERY, *resets])))
            x["busy"] = False
        if self.all.get(name) is x:  # else the owner signed in or out in the meantime
            self.changed(name, error)

    def forget(self, name):
        """The numbers of another login do not count."""
        self.all.pop(name, None)
