"""Only one wave runs for one GitHub repo, and only one build for one item: the lock file, and what it says about the run."""

import fcntl
import json
import os
import signal
import subprocess
import threading
import time
from contextlib import suppress
from pathlib import Path

import providers
from run_record import read_json
from shell import stop

LOCK = None  # the open lock file of this run. Each session gets it too, so a session that outlives this script holds the lock
RECORD = {}  # what the lock file says: the process, its folder, its start and its sessions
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
    take(lock_path(repo), lambda other: refusal(repo, other), folder=str(top), log=str(log), stop=str(stop_file))


def one_build(run_dir, folder, item):
    """Stop when another process, or one of its agents, still works on this item."""
    take(run_dir / "build.lock", lambda other: f"A build of {item} already runs in {other.get('folder', '(folder not known)')} (process {other.get('pid', 'not known')}). Wait until it ends.", folder=str(folder))


def take(path, message, **facts):
    """Take the lock of `path`, or stop with message(what the other run wrote in the file)."""
    global LOCK
    if LOCK and LOCK.name == str(path):  # this process has it already
        return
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
        stop(message(other))
    LOCK = f
    RECORD.clear()
    RECORD.update({"pid": os.getpid(), "started": time.strftime("%Y-%m-%d %H:%M %z"), **facts})
    write_record()


def free(path):
    """True when no process has the lock of `path`."""
    if not path.exists():
        return True
    with path.open("a+") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
    return True


def signal_to(pid, mark, sign, send):
    """Send a signal to a process of shipit. mark: what its command has (one text, or some), so another program that has an old number now is safe."""
    command = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout
    if any(m in command for m in ([mark] if isinstance(mark, str) else mark)):
        with suppress(OSError):  # it ended at this moment
            send(pid, sign)


def stop_run(path, patience=45):
    """Stop the run that has the lock of `path`, and each session that it started. A run that was killed can leave sessions, and they hold the lock."""
    def wait(seconds):
        end = time.monotonic() + seconds
        while not free(path) and time.monotonic() < end:
            time.sleep(0.2)
        return free(path)

    if free(path):
        return
    record = read_json(path) or {}
    pid, mark = record.get("pid"), "/skills/shipit/"
    if pid and mark in subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout:
        signal_to(pid, mark, signal.SIGTERM, os.kill)  # it stops its own sessions
        if wait(patience):
            return
        signal_to(pid, mark, signal.SIGKILL, os.killpg)
    for sign in (signal.SIGTERM, signal.SIGKILL):
        for session in (read_json(path) or {}).get("sessions", []):
            signal_to(session, providers.marks(), sign, os.killpg)
        if wait(10):
            return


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
