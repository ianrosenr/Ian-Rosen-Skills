"""Starts one headless session (an agent of the chosen provider, or the build of an item), waits for it, and stops it."""

import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from contextlib import suppress

import providers
import run_lock
import usage_limits
import usage_stop
from contracts import MODES, ROOT, no_git_hooks, rules_text, session_env
from run_record import write_json

RUNNING = set()  # the sessions of this process that run now
CLOSED = []  # not empty: stop_all() ran, so no session starts any more


def keep_awake(*how):
    """Stop the idle sleep of the Mac: it pauses each session, so a build of 2 minutes took 22. A closed lid still lets it sleep."""
    if sys.platform == "darwin":
        with suppress(OSError):
            subprocess.Popen(["caffeinate", "-i", "-s", *how], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def session(command, cwd, env, timeout, text="", stdout=None, started=None):
    """Run one session to its end. text: its input. Return (its output, its errors, True when it ended well).
    It has its own process group, so Ctrl+C in the terminal does not reach it: stop_all() stops it.
    stdout: a file that gets the output, and then the output here is "". started(process): runs when the session started."""
    if CLOSED:
        return "", "you stopped shipit", False
    p = subprocess.Popen(command, cwd=cwd, stdin=subprocess.PIPE, stdout=stdout or subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env,
                         start_new_session=True, pass_fds=(run_lock.LOCK.fileno(),) if run_lock.LOCK else ())
    RUNNING.add(p)
    if CLOSED:  # stop_all() ran at this moment
        kill(p)
    if run_lock.LOCK:
        with run_lock.RECORD_LOCK:
            run_lock.RECORD.setdefault("sessions", []).append(p.pid)
            run_lock.write_record()
    keep_awake("-w", str(p.pid))  # until the session ends
    if started:
        started(p)
    try:
        stdout, stderr = p.communicate(text, timeout=timeout)
    except subprocess.TimeoutExpired:
        kill(p)
        stdout, stderr = "", f"the session did not end after {timeout // 60} minutes, so shipit stopped it"
    RUNNING.discard(p)
    keep_awake("-t", "900")  # for the checks, the merge and the next start. Not longer: then only the owner can continue
    return stdout or "", stderr, p.returncode == 0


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


def headless(wt, mode, prompt, out, added=(), add_dir=None, resume=None, provider=None, on_full=None):
    """One headless session, as the contract of its mode says (rules/contracts.json). Save its JSON; return (ok, last part of its reply, session stats).
    providers.resolve() gives its provider and its model. `<out>-start.json` has both from the start of the session. The JSON has `provider`, `session_id` and `result` for each provider.
    The stats have `provider` and `model`, `why` when the provider is not the first one, `stopped` when the session reached its cost limit, and `full` when its provider reached its usage limit.
    A fresh session that stops at a usage limit runs again from its start on the next provider, each provider one time. on_full(stats): runs before that, so the caller can keep half-done work.
    resume: the id of an earlier session that gets this prompt. provider: the one that started that session: an id goes only to its own program, so there is no other provider for it."""
    tried, ends = [], {}  # ends: the name of each full provider -> when its limit starts again
    while True:
        now, model, why = providers.resolve(mode, provider, tried)
        if problem := providers.missing(now):
            return False, problem + (" It started this session, so only it can continue the session." if resume else f" Choose another one: shipit provider <{'|'.join([providers.AUTO, *providers.PROVIDERS])}>"), {}
        if out.parent.is_dir():  # shipit home shows who runs the step now, and reads its actions
            write_json(out.with_name(f"{out.stem}-start.json"), {"provider": now, "model": model})
        ok, said, stats, over = one(wt, mode, prompt, out, added, add_dir, resume, now, model)
        if not stats:
            return False, said[-400:], {}
        stats |= {"provider": now, "model": model, **({"why": why} if why else {})}
        if over:
            said = stats["stopped"] = f"it reached its limit of {MODES[mode]['budget_usd']} USD"
        if "full" not in stats:
            return ok, said[-400:], stats
        stats["full"] = usage_limits.mark_full(now, model, stats["full"])
        tried.append(now)
        ends[providers.name(now)] = stats["full"]
        said = usage_stop.text(ends)
        if resume or not providers.resolve(mode, None, tried)[0]:
            return False, said + ("" if resume else " No other provider can run now: wait until then, or sign in to another one (docs/providers.md)."), stats
        if on_full:
            on_full(stats)


def one(wt, mode, prompt, out, added, add_dir, resume, provider, model):
    """One session of one provider: what `headless` of its adapter gives."""
    out.parent.mkdir(parents=True, exist_ok=True)
    rules = out.with_name(f"{out.stem}-rules.md")
    rules.write_text(rules_text(mode, added))
    limit = MODES[mode]["minutes"] * 60  # without a limit, a session that hangs keeps the run open forever
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="irs-"))  # its own folder, so no session sees the files of another one
    env = {**session_env(mode, provider), "TMPDIR": tmp}
    try:
        return providers.adapter(provider).headless(session, mode, model, rules, wt, no_git_hooks(env) if MODES[mode].get("never_edits") else env, limit, prompt, out, add_dir, resume)
    finally:
        remove_copies(wt, tmp)
        shutil.rmtree(tmp, ignore_errors=True)


def remove_copies(wt, tmp):
    """Remove each git worktree that the session made in its own folder and left there."""
    rows = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=wt, stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout.splitlines()
    for path in (r.removeprefix("worktree ") for r in rows if r.startswith(f"worktree {tmp}/")):
        subprocess.run(["git", "worktree", "remove", "--force", "--force", path], cwd=wt, stdin=subprocess.DEVNULL, capture_output=True)


def plugin_commit():
    """The plugin cache folder has the commit as its name. A clone of the skills repo does not."""
    return ROOT.name if re.fullmatch(r"[0-9a-f]{7,40}", ROOT.name) else None
