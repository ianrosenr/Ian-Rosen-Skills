"""What the owner can start from the app: a run of shipit, its stop, a merge, and a change of a PR. shipit itself stays as it is."""

import subprocess
import sys
import threading
import time
from pathlib import Path

from contracts import ROOT
from programs import clean_env
from repos import running
from session_row import RunRow
from wave_report import PULL

ROLES = ROOT / "skills" / "shipit" / "roles.py"  # it runs the newest installed version, from a folder that no update changes


def gh(*args):
    r = subprocess.run(["gh", *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=90)
    if r.returncode:
        raise ValueError(f"GitHub said no: {(r.stderr or r.stdout).strip()[-400:]}")
    return r.stdout.strip()


class Runs:
    """The runs of shipit that this app started. A run has its own process, so it goes on when the app closes.
    ended: called with (repo name, PR number or "", the exit code, the last lines of its output)."""

    def __init__(self, folder, ended):
        self.folder, self.ended, self.now, self.lock = Path(folder), ended, {}, threading.Lock()
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)

    def start(self, repo, pr=""):
        key = (repo.name, str(pr))
        with self.lock:
            if key in self.now or (not pr and running(repo.github)):
                raise ValueError(f"shipit already runs in {repo.name}")
            log = self.folder / f"{repo.name}{f'-pr-{pr}' if pr else ''}.log"
            env = {k: v for k, v in clean_env().items() if k not in ("IRS_ROLE", "TERM_PROGRAM")} | {"IRS_HOME_RUN": "1"}  # ship.py then opens no window for a session
            with log.open("w") as out:
                p = subprocess.Popen([sys.executable, str(ROLES), "shipit", *([str(pr)] if pr else [])], cwd=repo.folder, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
            self.now[key] = int(time.time())
        threading.Thread(target=self.follow, args=(key, p, log), daemon=True).start()

    def follow(self, key, p, log):
        p.wait()
        with self.lock:
            self.now.pop(key, None)
        self.ended(*key, p.returncode, "\n".join(log.read_text(errors="replace").strip().splitlines()[-25:]))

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
