"""What the owner can start from the app: a run of shipit, its stop, a merge, and a change of a PR. shipit itself stays as it is."""

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from contracts import ROOT
from programs import clean_env
from repos import running
from run_record import read_json, write_json
from session_row import RunRow
from wave_report import PULL

ROLES = ROOT / "skills" / "shipit" / "roles.py"  # it runs the newest installed version, from a folder that no update changes


def gh(*args):
    r = subprocess.run(["gh", *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=90)
    if r.returncode:
        raise ValueError(f"GitHub said no: {(r.stderr or r.stdout).strip()[-400:]}")
    return r.stdout.strip()


def wait(pid):
    """Wait for the end of a run that an earlier start of the app made. Return its exit code, or None when nothing tells it."""
    try:
        return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])  # a restart keeps the process of the app, so the run can still be its child
    except ChildProcessError:
        while "skills/shipit/" in subprocess.run(["ps", "-o", "command=", "-p", str(pid), "-ww"], capture_output=True, text=True).stdout:
            time.sleep(1)
        return None


class Runs:
    """The runs of shipit that this app started. A run has its own process, so it goes on when the app closes.
    A file keeps them, so the next start of the app follows them: resume().
    ended: called with (repo name, PR number or "", the exit code or None, the last lines of its output)."""

    def __init__(self, folder, ended):
        self.folder, self.ended, self.now, self.lock = Path(folder), ended, {}, threading.Lock()
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.file, self.finishing = self.folder / "runs.json", 0
        self.ending = []  # the records of runs that ended, while the app did not tell their end yet
        kept = (read_json(self.file) or {}).get("runs", [])
        self.pids = {(x["repo"], x["pr"]): x["pid"] for x in kept}
        self.now = {(x["repo"], x["pr"]): x["since"] for x in kept}

    def save(self):
        now = [{"repo": name, "pr": pr, "since": since, "pid": self.pids[(name, pr)]} for (name, pr), since in self.now.items()]
        write_json(self.file, {"runs": [*self.ending, *now]})

    def log(self, key):
        return self.folder / f"{key[0]}{f'-pr-{key[1]}' if key[1] else ''}.log"

    def resume(self):
        """Follow the runs of an earlier start of the app."""
        for key in list(self.now):
            threading.Thread(target=self.follow, args=(key, None), daemon=True).start()

    def chats_file(self, name):
        return self.folder / f"{name}.chats.json"

    def write_chats(self, name, busy):
        """The items of a repo whose chat works. The run does not build their corrected plan (wave.py). The caller has the lock."""
        write_json(self.chats_file(name), {"items": sorted(c.split(":")[1] for c in busy if c.startswith(f"{name}:"))})

    def tell_chats(self, busy):
        """Give each run of the items the chats that work now."""
        with self.lock:
            for name, pr in self.now:
                if not pr:
                    self.write_chats(name, busy)

    def start(self, repo, pr="", busy=()):
        """busy: the ids of the chats that work now."""
        key = (repo.name, str(pr))
        with self.lock:
            if key in self.now or (not pr and running(repo.github)):
                raise ValueError(f"shipit already runs in {repo.name}")
            log = self.log(key)
            env = {k: v for k, v in clean_env().items() if k not in ("IRS_ROLE", "TERM_PROGRAM")} | {"IRS_HOME_RUN": "1"}  # ship.py then opens no window for a session
            if not pr:
                self.write_chats(repo.name, busy)
                env["IRS_CHATS_FILE"] = str(self.chats_file(repo.name))
            with log.open("w") as out:
                p = subprocess.Popen([sys.executable, str(ROLES), "shipit", *([str(pr)] if pr else [])], cwd=repo.folder, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
            self.now[key], self.pids[key] = int(time.time()), p.pid
            self.save()
        threading.Thread(target=self.follow, args=(key, p), daemon=True).start()

    def follow(self, key, p):
        code = p.wait() if p else wait(self.pids[key])
        with self.lock:
            record = {"repo": key[0], "pr": key[1], "since": self.now.pop(key, 0), "pid": self.pids[key]}
            self.ending.append(record)
            self.finishing += 1
        try:
            self.ended(*key, code, "\n".join(self.log(key).read_text(errors="replace").strip().splitlines()[-25:]))
        finally:
            with self.lock:
                self.ending.remove(record)
                self.save()  # after the message: the record goes when the app told the end
                self.finishing -= 1

    def active(self) -> list[RunRow]:
        with self.lock:
            return [{"repo": name, "pr": pr, "since": since} for (name, pr), since in self.now.items()]


def stop(repo):
    """No new agent starts, and the agents that run come to their end. It is the same as one Ctrl+C. The next start of the owner removes the file."""
    record = running(repo.github)
    file = Path(record["stop"]) if record and record.get("stop") else repo.common / "shipit" / "wave-stop"  # no run: the app then starts none by itself
    file.parent.mkdir(exist_ok=True)
    file.touch()


def merge(url, sha):
    """Merge exactly the code that the owner saw: another commit on the branch stops it."""
    name, number = PULL.search(url).groups()
    gh("pr", "merge", number, "--squash", "--repo", name, "--match-head-commit", sha)


def ask_change(url, text):
    """Put the words of the owner on the PR as a review. The agents of shipit read the last review (pr_threads.py)."""
    name, number = PULL.search(url).groups()
    gh("pr", "review", number, "--repo", name, "--comment", "--body", text)
    return name, number
