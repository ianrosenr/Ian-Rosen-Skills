"""How full the plan of each provider is, and which provider can run now. providers.py chooses the provider of a session with it.

The adapter of a provider reads the numbers from its program, with no model call. One file keeps the last answer of each provider for some minutes.
A lock on that file lets only one process read at a time, so parallel builds do not each start the programs.
"""

import fcntl
import json
import re
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import providers

FILE = Path.home() / ".config" / "shipit" / "usage.json"  # {provider: {at, ready, limits, full_until, marked}}. marked: when full_until was written
KEEP, KEEP_FAILED = 300, 60  # seconds that an answer counts, and an answer with no numbers. The servers of the programs have their own request limit
FREE = 99  # percent. Below it, a limit is not full
NOT_KNOWN = 3600  # seconds that a provider counts as full, when nothing says when its limit starts again


@contextmanager
def kept():
    """The content of the file, for one process at a time. A change of it is written at the end."""
    FILE.parent.mkdir(parents=True, exist_ok=True)
    with FILE.with_suffix(".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            data = json.loads(FILE.read_text())
        except (OSError, ValueError):
            data = {}
        before = json.dumps(data)
        yield data
        if json.dumps(data) != before:
            FILE.write_text(json.dumps(data))


def ask(provider):
    """What the program says now: (it is installed and signed in, its limits or None). limits: [{name, percent, resets, model}], see `usage()` in each adapter."""
    adapter = providers.adapter(provider)
    try:
        ready = not providers.missing(provider) and adapter.signed_in()
        return ready, adapter.usage(tempfile.gettempdir()) if ready else None
    except Exception:  # signed out, no network, too many requests, or an answer with another shape. No number is better than a wrong one
        return not providers.missing(provider), None


def wrong(x, limits):
    """True when new numbers show that a provider is not full, so its mark does not count any more. The owner can have more usage before the time of the mark.
    A mark counts for KEEP seconds in each case: the numbers can be a little late, and a session that stops again must not start again at once."""
    known = [r["percent"] for r in limits or [] if r.get("percent") is not None]
    return bool(known) and max(known) < FREE and time.time() - x.get("marked", 0) >= KEEP


def about(provider, fresh=False):
    """{ready, limits, at, full_until} of a provider. limits is None when the program gave no numbers. fresh: ask the program now."""
    with kept() as data:
        x = data.get(provider) or {}
        if fresh or time.time() - x.get("at", 0) > (KEEP if x.get("limits") is not None else KEEP_FAILED):
            ready, limits = ask(provider)
            mark = {} if wrong(x, limits) else {k: x[k] for k in ("full_until", "marked") if k in x}
            x = data[provider] = {"full_until": 0, **mark, "at": time.time(), "ready": ready, "limits": limits}
        return x


def counts(limit, model):
    """True when a limit counts for a model. A limit of one model (for example the weekly limit of another model) does not count for the others."""
    short = lambda text: re.sub(r"[^a-z0-9]", "", str(text).lower())  # noqa: E731
    return not limit.get("model") or short(limit["model"]) in short(model) or short(model) in short(limit["model"])


def used(x, model):
    """The same as percent(), from an answer of about(). It reads no file, so it does not wait."""
    if x.get("full_until", 0) > time.time():
        return 100
    if x.get("limits") is None:
        return None
    return max([r["percent"] for r in x["limits"] if counts(r, model) and r.get("percent") is not None], default=0)  # a limit with no number does not count


def ends(x, model):
    """When the full limits that count for a model start again, from an answer of about(). 0: the program did not say it."""
    return max([r["resets"] for r in x.get("limits") or [] if counts(r, model) and (r.get("percent") or 0) >= FREE and (r.get("resets") or 0) > time.time()], default=0)  # two full limits: the later one counts


def percent(provider, model):
    """The highest use of the limits that count for a model, in percent. 100 while the provider is marked as full. None: not known."""
    return used(about(provider), model)


def full_until(provider):
    """When the limit of a provider that is marked as full starts again, in seconds. 0: it is not marked."""
    with kept() as data:
        until = (data.get(provider) or {}).get("full_until", 0)
    return about(provider)["full_until"] if until > time.time() else 0  # new numbers can show that the mark is wrong


def mark_full(provider, model, until=0):
    """A session of this provider stopped at a usage limit. until: when the limit starts again, if the program said it. Return the time that counts."""
    if not until:
        until = ends(about(provider, fresh=True), model) or time.time() + NOT_KNOWN
    with kept() as data:
        data.setdefault(provider, {}).update(full_until=until, marked=time.time())
    return until
