"""Runs one short command, and stops shipit with a message for the owner."""

import os
import signal
import subprocess

# Seconds that one git or gh command can take.
RUN_TIMEOUT = 120


def run(*cmd, cwd=None, check=True):
    """The output of a short command. A command that hangs (for example git behind a Keychain window) must not stop the loop."""
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=RUN_TIMEOUT)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)  # its child processes too: git starts several
        except OSError:
            pass  # it ended at this moment
        p.communicate()
        out, err = "", f"no answer after {RUN_TIMEOUT} s. Look for a window that asks for a password"
    if check and p.returncode:
        stop(f"{' '.join(cmd)} failed: {err.strip()[-300:]}")
    return out.strip()


class Stop(Exception):
    pass


def stop(message):
    raise Stop(message)


def common_dir(path):
    return (path / run("git", "rev-parse", "--git-common-dir", cwd=path)).resolve()
