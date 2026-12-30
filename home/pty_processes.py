"""Which processes belong to a terminal of the window, and how to end all of them."""

import os
import signal
import subprocess
import time

PS = "/bin/ps"


def table():
    """pid -> (parent, state, name) of each process. An error when ps gives no answer."""
    r = subprocess.run([PS, "-axo", "pid=,ppid=,stat=,comm="], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10, check=True)
    rows = (line.split(None, 3) for line in r.stdout.splitlines())
    return {int(pid): (int(parent), state, name) for pid, parent, state, name in rows}


def session(leader, pids):
    """The ones of `pids` that are in the session of `leader`."""
    found = set()
    for pid in pids:
        try:
            if os.getsid(pid) == leader:
                found.add(pid)
        except OSError:
            pass
    return found


def members(leader, rows, seen=frozenset()):
    """The live processes of the terminal whose first program is `leader`: its session, its children, and the ones in `seen`."""
    found = ({leader, *seen} & rows.keys()) | session(leader, rows)
    while more := {pid for pid, (parent, *_) in rows.items() if parent in found} - found:
        found |= more
    return {pid for pid in found if "Z" not in rows[pid][1]}  # Z: it ended already


def send(pid, sign):
    try:
        os.kill(pid, sign)
    except OSError:
        pass  # it ended just now


def end_all(leader):
    """End each process of the terminal. First SIGHUP, as a closed terminal does. SIGKILL for what stays."""
    seen = set()
    for sign, wait in ((signal.SIGHUP, 1), (signal.SIGKILL, 3)):
        until, told = time.monotonic() + wait, set()
        while time.monotonic() < until:
            try:
                found = members(leader, table(), seen)
            except (OSError, ValueError, subprocess.SubprocessError):
                for pid in session(leader, range(2, 100_000)):  # no list of processes: ask for each number that macOS gives
                    send(pid, signal.SIGKILL)
                return
            if not found:
                return
            seen |= found
            for pid in found - told:
                send(pid, sign)
                send(pid, signal.SIGCONT)  # a stopped program gets the signal only when it runs again
            told |= found
            time.sleep(0.05)
