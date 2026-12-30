"""Runs a check and records its time, CPU, memory and result. The check gets the same command, variables and exit code as with no record.

The file `.git/irs-test-mode` of a repo turns the record on: it holds the word `measure`. No file -> the check only runs.
"""

import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

from testing import key, store

MODE = "irs-test-mode"
COLOR = re.compile(r"\x1b\[[0-9;]*m")


def counts(output):
    """(passed, failed, skipped) of the last summary of pytest or vitest. An error of pytest counts as failed."""
    for line in reversed(COLOR.sub("", output).splitlines()):
        if "Test Files" in line:
            continue
        found = {}
        for n, word in re.findall(r"(\d+) (passed|failed|skipped|errors?)\b", line):
            word = "failed" if word.startswith("error") else word
            found[word] = found.get(word, 0) + int(n)
        if found:
            return tuple(found.get(w, 0) for w in ("passed", "failed", "skipped"))
    return 0, 0, 0


def measures(top):
    try:
        return (Path(key.git(top, "rev-parse", "--path-format=absolute", "--git-common-dir")) / MODE).read_text().strip() == "measure"
    except (OSError, subprocess.SubprocessError):
        return False


def execute(command, cwd, env, timeout):
    """(CompletedProcess, seconds, resource usage). The usage counts each process of the run that ended."""
    with tempfile.TemporaryFile() as out:
        start = time.monotonic()
        p = subprocess.Popen(["bash", "-c", command], cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
        late = threading.Event()

        def stop():
            late.set()
            os.kill(p.pid, signal.SIGKILL)

        limit = threading.Timer(timeout, stop)
        limit.start()
        try:
            _, status, usage = os.wait4(p.pid, 0)
        except BaseException:  # shipit itself stops: the check stops too
            os.kill(p.pid, signal.SIGKILL)
            raise
        finally:
            limit.cancel()
        p.returncode = os.waitstatus_to_exitcode(status)
        seconds = time.monotonic() - start
        out.seek(0)
        return subprocess.CompletedProcess(command, None if late.is_set() else p.returncode, out.read()), seconds, usage


def run(command, top, env, timeout, caller, folder="."):
    """Run a command of bash in `folder` of the worktree `top`. Return a CompletedProcess, with stdout and stderr together. Over the limit -> TimeoutExpired."""
    on = not env.get("IRS_TEST_RUN") and measures(top)
    number, before = uuid.uuid4().hex[:12], None
    if on:
        try:
            before = key.of(top, folder, command, env)
        except (OSError, subprocess.SubprocessError):
            pass  # a run with no key still has its times
    at = time.time()
    done, seconds, usage = execute(command, Path(top) / folder, {**env, "IRS_TEST_RUN": number} if on else env, timeout)
    if on:
        try:
            save(number, at, command, top, env, caller, folder, before, done, seconds, usage)
        except (OSError, subprocess.SubprocessError, store.sqlite3.Error, store.Newer) as e:
            print(f"shipit: the record of a check was not saved: {e}", file=sys.stderr)
    if done.returncode is None:
        raise subprocess.TimeoutExpired(command, timeout, done.stdout)
    return done


def save(number, at, command, top, env, caller, folder, before, done, seconds, usage):
    text = done.stdout.decode(errors="replace")
    passed, failed, skipped = counts(text)
    workers = re.search(r"(?:^|\s)-n[ =]?(\d+)", command)
    store.add({
        "id": number, "at": at, "repo": Path(key.git(top, "rev-parse", "--path-format=absolute", "--git-common-dir")).parent.name, "worktree": str(top),
        "branch": key.git(top, "rev-parse", "--abbrev-ref", "HEAD"), "folder": folder, "command": command, "caller": caller, "key": before,
        "changed": int(before != key.of(top, folder, command, env)), "queued": 0, "seconds": seconds, "cpu": usage.ru_utime + usage.ru_stime,
        "memory_mb": usage.ru_maxrss / (1 << 20 if os.uname().sysname == "Darwin" else 1 << 10), "workers": int(workers[1]) if workers else 1,
        "exit": done.returncode, "passed": passed, "failed": failed, "skipped": skipped})
