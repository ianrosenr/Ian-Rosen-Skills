"""Starts one headless Claude session and reads its result."""

import json
import re
import subprocess
import sys
from contextlib import suppress
from pathlib import Path

import wave_lock
from roles import claude_args, session_env

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
# Seconds that one session can take. The longest real one took about 25 minutes. Without a limit, one that hangs keeps the run open forever.
SESSION_TIMEOUT = 2 * 60 * 60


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
            subprocess.Popen(["caffeinate", "-i", "-s", *how], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def claude(wt, role, prompt, out, env=None, add_dir=None):
    """One fresh headless session with the context of its role (roles.py). Save its JSON; return (ok, last part of its reply, session stats)."""
    r = subprocess.Popen(
        ["claude", "-p", prompt, "--plugin-dir", str(PLUGIN_ROOT), "--permission-mode", "auto", "--output-format", "json", *claude_args(role)]
        + (["--add-dir", str(add_dir)] if add_dir else []),
        cwd=wt, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**session_env(role), **(env or {})},
        pass_fds=(wave_lock.LOCK.fileno(),) if wave_lock.LOCK else (),
    )
    if wave_lock.LOCK:
        with wave_lock.RECORD_LOCK:
            wave_lock.RECORD.setdefault("sessions", []).append(r.pid)
            wave_lock.write_record()
    keep_awake("-w", str(r.pid))  # until the session ends
    try:
        stdout, stderr = r.communicate(timeout=SESSION_TIMEOUT)
    except subprocess.TimeoutExpired:
        r.terminate()  # claude then stops its own child processes
        try:
            r.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            r.kill()
        stdout, stderr = "", f"the session did not end after {SESSION_TIMEOUT // 60} minutes, so shipit stopped it"
    keep_awake("-t", "900")  # for the checks, the merge and the next start. Not longer: then only the owner can continue
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(stdout or stderr)
    try:
        reply = json.loads(stdout)
        return r.returncode == 0 and not reply.get("is_error"), str(reply.get("result", ""))[-400:], session_stats(reply)
    except (ValueError, TypeError, AttributeError):  # no JSON, or JSON of another form
        return False, (stderr or stdout)[-400:], {}


def plugin_commit():
    """The plugin cache folder has the commit as its name. A clone of the skills repo does not."""
    return PLUGIN_ROOT.name if re.fullmatch(r"[0-9a-f]{7,40}", PLUGIN_ROOT.name) else None
