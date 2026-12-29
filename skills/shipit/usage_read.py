"""Asks an installed program a question with no model call: start it, send it some JSON lines, and return the first line of its output that fits."""

import json
import subprocess
import threading
from contextlib import suppress

TIMEOUT = 60


def answer(command, messages, folder, wanted, env=None, timeout=TIMEOUT):
    """command: the program and its options. Return the first JSON line that `wanted` accepts. No such line: ValueError."""
    p = subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    timer = threading.Timer(timeout, p.kill)
    timer.start()
    try:
        p.stdin.write("".join(json.dumps(m) + "\n" for m in messages))
        p.stdin.flush()  # it stays open: a program can end when its input ends
        for line in p.stdout:
            if line.startswith("{") and wanted(data := json.loads(line)):
                return data
        raise ValueError("no answer")
    finally:
        with suppress(OSError):
            p.stdin.close()  # the program ends now, and first writes what it must
        with suppress(subprocess.TimeoutExpired):
            p.wait(5)
        timer.cancel()
        p.kill()
        p.wait()
        p.stdout.close()
