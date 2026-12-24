"""Only one wave runs for one GitHub repo: the lock file, and what it says about the wave."""

import fcntl
import json
import os
import threading
import time
from pathlib import Path

from shell import stop

LOCK = None  # the open lock file of this wave (one_wave). Each session gets it too, so a session that outlives this script holds the lock
RECORD = {}  # what the lock file says: the wave, its folder, its start and its sessions
RECORD_LOCK = threading.Lock()


def lock_path(repo):
    """One lock file for each GitHub repo, so a second clone of the repo sees it too."""
    return Path.home() / ".claude" / "shipit" / "waves" / (repo.lower().replace("/", "--") + ".lock")


def write_record():
    LOCK.seek(0)
    LOCK.truncate()
    LOCK.write(json.dumps(RECORD))
    LOCK.flush()


def one_wave(repo, top, log, stop_file):
    """Stop when another wave of this GitHub repo, or one of its sessions, still runs: a second wave removes its worktrees
    and starts each session a second time. The system frees the lock when the wave and each of its sessions ended."""
    global LOCK
    path = lock_path(repo)
    path.parent.mkdir(parents=True, exist_ok=True)
    f = path.open("a+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.seek(0)
        try:
            other = json.loads(f.read())
        except ValueError:
            other = {}
        f.close()
        stop(refusal(repo, other))
    LOCK = f
    RECORD.clear()
    RECORD.update({"pid": os.getpid(), "folder": str(top), "started": time.strftime("%Y-%m-%d %H:%M %z"), "log": str(log), "stop": str(stop_file)})
    write_record()


def refusal(repo, other):
    """The message for a second wave: what runs, where, since when, and how to stop it."""
    where = f" It started {other.get('started', '(time not known)')} in {other.get('folder', '(folder not known)')}."
    how = f" Progress: tail -f {other['log']}. To stop it: touch {other['stop']}. It then starts no new session, and the sessions that run come to their end." if other.get("log") else ""
    try:
        pid = int(other.get("pid", 0))
        live = pid > 0 and os.kill(pid, 0) is None  # no signal: it only tests that the process is there
    except (OSError, ValueError):
        live = False
    if not other.get("pid"):
        return f"A wave for {repo} starts at this moment. Wait one minute, then run /irs:shipit again to see its state."
    if live:
        return f"A wave already runs for {repo} (process {other['pid']}).{where}{how} Wait until it ends, then run /irs:shipit again."
    sessions = " ".join(str(p) for p in other.get("sessions", []))
    return (f"A wave already runs for {repo}: wave.py ended, but one of its sessions still runs.{where} Session processes: {sessions or 'not known'}. "
            "Wait until they end, or stop them (kill <process>). Then run /irs:shipit again.")
