"""The versions of the app: it gets a merged one, checks that it can start, and tells boot.py to start it. boot.py has the files of the state."""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import boot
import roles
import service

EVERY = float(os.environ.get("IRS_HOME_EVERY", 240))  # seconds between two looks for a new version: at least one in 5 minutes, also when the update takes some time
LINK_DAYS = 30  # how long the name of a deleted copy stays as a link to a newer version
LOAD = """import importlib, sys
from pathlib import Path
folders = [Path(sys.argv[1]) / "home", Path(sys.argv[1]) / "skills" / "shipit"]
sys.path[:0] = map(str, folders)
for file in sorted(f for folder in folders for f in folder.glob("*.py")):
    importlib.import_module(file.stem)
"""  # each file of the app and of shipit, so an error in one of them shows before the restart


def problem(copy):
    """Why the app of this folder cannot start, or ""."""
    try:
        r = subprocess.run([sys.executable, "-B", "-c", LOAD, str(copy)], cwd=copy, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)
    return "" if r.returncode == 0 else (r.stderr.strip().splitlines() or [f"exit code {r.returncode}"])[-1]


class Versions:
    """running: the id of the version of this app. changed: called when pending or failed changes. since: when it went live, after live()."""

    def __init__(self, folder, running, changed=lambda: None):
        self.folder, self.running, self.changed, self.pending = Path(folder), running, changed, ""
        self.since = 0.0
        state = boot.read(self.folder)
        # the newest version that does not start. A version that is not the good one is newer than it
        self.failed = state["failed"] if state["failed"] in state["bad"] and self.running == state["good"] else ""

    def live(self):
        """This version runs now. Its first start gives the time that the window shows, and a restart keeps it."""
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        state = boot.read(self.folder)
        if state["live"][0] != self.running:
            state["live"] = [self.running, time.time()]
            boot.write(self.folder, state)
        self.since = state["live"][1]

    def follow(self):
        """Runs in a thread, until the app ends."""
        while True:
            try:
                self.check()
            except Exception as e:  # for example a full disk. The next look tries again
                print(f"new version: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            time.sleep(EVERY)

    def check(self):
        """Get the newest skills with the update step of shipit. A new version that can start waits in `pending`."""
        (self.folder / "versions").mkdir(mode=0o700, parents=True, exist_ok=True)
        source = roles.update_plugin(self.folder)
        if not source:  # no network
            return
        name, before = boot.ident(source), (self.pending, self.failed)
        state = boot.read(self.folder)
        if name == self.running:
            self.pending, self.failed = "", ""
            if state["failed"]:
                boot.write(self.folder, {**state, "failed": ""})
        elif name in state["bad"]:
            self.pending, self.failed = "", name
        elif name != self.pending:
            boot.copy(self.folder, source)
            if wrong := problem(self.folder / "versions" / name):
                print(f"The new version {name} does not start: {wrong}", flush=True)
                boot.write(self.folder, {**boot.read(self.folder), "bad": [*state["bad"], name], "failed": name})
                self.pending, self.failed = "", name
            else:
                self.pending, self.failed = name, ""
        if (self.pending, self.failed) != before:
            self.changed()

    def offer(self, source):
        """The next start of boot.py tries the version of this folder. The owner typed `irs home`."""
        (self.folder / "versions").mkdir(mode=0o700, parents=True, exist_ok=True)
        name, state = boot.copy(self.folder, source), boot.read(self.folder)
        boot.write(self.folder, {**state, "next": "" if name == state["good"] else name, "tries": 0, "bad": [x for x in state["bad"] if x != name]})

    def adopt(self):
        """Make boot.py start the pending version. Return the file to run."""
        boot.write(self.folder, {**boot.read(self.folder), "next": self.pending, "tries": 0})
        return self.folder / "boot.py"

    def started(self):
        """This version started correctly. It is the one to go back to."""
        state = boot.read(self.folder)
        failed = state["failed"] if self.running == state["good"] else ""  # a newer version started
        boot.write(self.folder, {**state, "good": self.running, "next": "" if state["next"] == self.running else state["next"], "tries": 0, "failed": failed})
        self.keep_boot()
        if service.FILE.exists() and self.folder == boot.app_folder(Path.home() / ".claude" / "shipit" / "home"):
            service.write(self.folder / "boot.py", Path.home() / ".claude" / "shipit" / "home" / "home.log")  # an older install starts roles.py. From the next login it starts boot.py

    def keep_boot(self):
        """The copy of boot.py that launchd and a restart run. It is the one of this version, which starts."""
        part = self.folder / "boot.part"
        shutil.copyfile(Path(__file__).resolve().parent / "boot.py", part)
        part.replace(self.folder / "boot.py")

    def not_tried(self):
        """This start failed for a cause outside the version, so it does not count."""
        boot.write(self.folder, {**boot.read(self.folder), "tries": 0})

    def prune(self, used=()):
        """Delete the copies that no start and no process needs. used: the files of the builds that are not at their end.
        A deleted copy leaves a link with its name to this version, for LINK_DAYS: the conversation of a chat from before still has the old paths of act.py and of the proof script."""
        state = boot.read(self.folder)
        processes = subprocess.run(["ps", "-axo", "command="], capture_output=True, text=True, errors="replace").stdout
        for copy in (self.folder / "versions").glob("*"):
            path = str(copy)
            if copy.is_symlink():
                if time.time() - copy.lstat().st_mtime > LINK_DAYS * 86400:
                    copy.unlink(missing_ok=True)
            elif copy.name not in (self.running, self.pending, state["good"], state["next"]) and path not in processes and not any(path in x for x in used):
                shutil.rmtree(copy, ignore_errors=True)
                if not copy.exists() and (self.folder / "versions" / self.running).is_dir():
                    copy.symlink_to(self.running)  # a later version makes that copy a link too, so the chain ends at the version that runs
