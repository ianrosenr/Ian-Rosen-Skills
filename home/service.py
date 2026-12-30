"""Keeps the app ready with no terminal: macOS (launchd) starts it when the owner logs in, and again after a crash."""

import os
import plistlib
import subprocess
import sys
import time
from pathlib import Path

NAME = "com.irskills.shipit-home"
FILE = Path.home() / "Library" / "LaunchAgents" / f"{NAME}.plist"


def plist(boot, log):
    """boot: the copy of boot.py in the folder of the app. It starts home.py of the last version that works."""
    return {"Label": NAME, "ProgramArguments": [sys.executable, str(boot)], "RunAtLoad": True, "KeepAlive": True, "ProcessType": "Interactive",
            "AbandonProcessGroup": True,  # a run of shipit goes on when the app stops
            "EnvironmentVariables": {"PATH": os.environ["PATH"], "LANG": "en_US.UTF-8"}, "StandardOutPath": str(log), "StandardErrorPath": str(log)}


def launchctl(*args):
    return subprocess.run(["launchctl", *args], capture_output=True, text=True)


def remove():
    """Stop the app, and do not start it again at the next login."""
    launchctl("bootout", f"gui/{os.getuid()}/{NAME}")
    FILE.unlink(missing_ok=True)
    end = time.monotonic() + 15
    while launchctl("print", f"gui/{os.getuid()}/{NAME}").returncode == 0 and time.monotonic() < end:
        time.sleep(0.3)


def write(boot, log):
    """The file of launchd. It counts from the next start of the job."""
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_bytes(plistlib.dumps(plist(boot, log)))


def install(boot, log):
    """Start the app now and at each login. Return "" or the problem."""
    remove()
    write(boot, log)
    r = launchctl("bootstrap", f"gui/{os.getuid()}", str(FILE))
    return "" if r.returncode == 0 else (r.stderr or r.stdout).strip()
