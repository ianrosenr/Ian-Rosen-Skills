"""Starts one headless session (Claude, or the build of an item), waits for it, and stops it."""

import json
import os
import re
import signal
import subprocess
import sys
from contextlib import suppress
from pathlib import Path

import run_lock
from roles import claude_args, session_env

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
# Seconds that one session can take. The longest real one took about 25 minutes. Without a limit, one that hangs keeps the run open forever.
SESSION_TIMEOUT = 2 * 60 * 60
RUNNING = set()  # the sessions of this process that run now
CLOSED = []  # not empty: stop_all() ran, so no session starts any more


def session_stats(reply):
    """Cost, calls, minutes and cache lifetime of one headless session, from its JSON output."""
    cache = (reply.get("usage") or {}).get("cache_creation") or {}
    m5, h1 = cache.get("ephemeral_5m_input_tokens", 0), cache.get("ephemeral_1h_input_tokens", 0)
    return {
        "usd": round(reply.get("total_cost_usd") or 0, 2),
        "calls": reply.get("num_turns"),
        "minutes": round((reply.get("duration_ms") or 0) / 60000, 1),
        "cache": "5m" if m5 and not h1 else "1h" if h1 and not m5 else "mixed" if m5 else "none",
    }


def keep_awake(*how):
    """Stop the idle sleep of the Mac: it pauses each session, so a build of 2 minutes took 22. A closed lid still lets it sleep."""
    if sys.platform == "darwin":
        with suppress(OSError):
            subprocess.Popen(["caffeinate", "-i", "-s", *how], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def session(command, cwd, env, timeout):
    """Run one session to its end. Return (its output, its errors, True when it ended well).
    It has its own process group, so Ctrl+C in the terminal does not reach it: stop_all() stops it."""
    if CLOSED:
        return "", "you stopped shipit", False
    p = subprocess.Popen(command, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env,
                         start_new_session=True, pass_fds=(run_lock.LOCK.fileno(),) if run_lock.LOCK else ())
    RUNNING.add(p)
    if CLOSED:  # stop_all() ran at this moment
        kill(p)
    if run_lock.LOCK:
        with run_lock.RECORD_LOCK:
            run_lock.RECORD.setdefault("sessions", []).append(p.pid)
            run_lock.write_record()
    keep_awake("-w", str(p.pid))  # until the session ends
    try:
        stdout, stderr = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill(p)
        stdout, stderr = "", f"the session did not end after {timeout // 60} minutes, so shipit stopped it"
    RUNNING.discard(p)
    keep_awake("-t", "900")  # for the checks, the merge and the next start. Not longer: then only the owner can continue
    return stdout, stderr, p.returncode == 0


def kill(p):
    """Stop a session and its child processes: first a request, then by force."""
    for sign, patience in ((signal.SIGTERM, 30), (signal.SIGKILL, 10)):  # 30: a build first stops its own agent
        with suppress(OSError):  # it ended at this moment
            os.killpg(p.pid, sign)
        with suppress(subprocess.TimeoutExpired, ValueError):  # ValueError: another thread reads its output
            p.wait(timeout=patience)
            return


def stop_all():
    """Stop each session that runs now, and start no other one."""
    CLOSED.append(True)
    for p in list(RUNNING):
        with suppress(OSError):
            os.killpg(p.pid, signal.SIGTERM)
    for p in list(RUNNING):
        kill(p)


def claude(wt, role, prompt, out, env=None, add_dir=None, resume=None):
    """One headless session with the context of its role (roles.py). Save its JSON; return (ok, last part of its reply, session stats).
    resume: the id of an earlier session that gets this prompt. Else the session is fresh."""
    stdout, stderr, ended_well = session(
        ["claude", "-p", prompt, "--plugin-dir", str(PLUGIN_ROOT), "--permission-mode", "auto", "--output-format", "json", *claude_args(role)]
        + (["--add-dir", str(add_dir)] if add_dir else []) + (["--resume", resume] if resume else []),
        wt, {**session_env(role), **(env or {})}, SESSION_TIMEOUT)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(stdout or stderr)
    try:
        reply = json.loads(stdout)
        return ended_well and not reply.get("is_error"), str(reply.get("result", ""))[-400:], session_stats(reply)
    except (ValueError, TypeError, AttributeError):  # no JSON, or JSON of another form
        return False, (stderr or stdout)[-400:], {}


def plugin_commit():
    """The plugin cache folder has the commit as its name. A clone of the skills repo does not."""
    return PLUGIN_ROOT.name if re.fullmatch(r"[0-9a-f]{7,40}", PLUGIN_ROOT.name) else None
