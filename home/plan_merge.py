"""Merges an open PR that only checks boxes in plan.md, when its checks pass. The owner presses nothing, and no run of shipit is necessary.

Owner, 2026-12-27: "merges that just change the plan are always allowed to go without my approval".
The merge is the one of shipit (plan_pr.py): it never uses --admin, and the file `.git/irs-owner-merges` turns it off.
"""

import subprocess
import threading
import time

import plan_pr
import plan_tick
from checks import has_ci, runs_on_pr
from plan_md import plan_checks
from repos import checks, open_prs
from run_record import read_json, write_json

LIMIT = 600  # seconds that a PR can wait with no check that runs, before it goes back to the owner


def read(folder, *args):
    """The output of git with each line end as it is, or None when git failed."""
    r = subprocess.run(["git", *args], cwd=folder, capture_output=True, timeout=20, check=False)
    return r.stdout.decode() if r.returncode == 0 else None


def only_checks(folder, number, sha):
    """True when the commit of the PR only checks boxes in plan.md, seen from its merge base with main. None: git cannot read it now."""
    try:
        if read(folder, "cat-file", "-e", f"{sha}^{{commit}}") is None:
            read(folder, "fetch", "-q", "--no-write-fetch-head", "origin", f"pull/{number}/head")
        base = (read(folder, "merge-base", "origin/main", sha) or "").strip()
        changed = read(folder, "diff", "--raw", "--no-renames", base, sha) if base else None
        if changed is None:
            return None
        rows = [x.split() for x in changed.splitlines()]  # :<old mode> <new mode> <old> <new> <status> <path>
        if len(rows) != 1 or rows[0][4:] != ["M", "plan.md"] or rows[0][0] != f":{rows[0][1]}" or not rows[0][1].startswith("100"):
            return False  # another file, or plan.md is not the same kind of file any more
        return bool(plan_checks(read(folder, "show", f"{base}:plan.md"), read(folder, "show", f"{sha}:plan.md")))
    except UnicodeDecodeError:
        return False
    except (OSError, subprocess.TimeoutExpired):
        return None


def may(p):
    """The facts of GitHub that each such PR must have. One changed file is checked here, and its name in only_checks()."""
    return not p.get("isCrossRepository", True) and not p.get("isDraft") and p.get("baseRefName") == "main" and p.get("changedFiles") == 1


def ci(repo):
    """True when a PR of the repo gets checks: main or the main folder has a workflow for that."""
    names = (read(repo.folder, "ls-tree", "--name-only", "origin/main", ".github/workflows/") or "").splitlines()
    return has_ci(repo.folder) or any(n.endswith((".yml", ".yaml")) and runs_on_pr(read(repo.folder, "show", f"origin/main:{n}") or "") for n in names)


def passed(repo, p):
    """A new PR shows no check for some seconds: in a repo with CI that is not a pass."""
    said = checks(p)
    return p["mergeable"] == "MERGEABLE" and (said == "passed" or said == "none" and not ci(repo))


class PlanMerges:
    def __init__(self, file, say, ended):
        """file: the commits that the lead chat heard about. say: called with a text for the lead chat. ended: called after a merge try."""
        self.file, self.say, self.ended = file, say, ended
        self.told = read_json(file) or {}  # "<repo>#<PR>" -> its commit
        self.boxes = {}  # (folder, commit) -> only_checks()
        self.since = {}  # (repo, PR) -> (its commit, since when it waits)
        self.refused = {}  # (repo, PR) -> (its commit, why the merge failed). That commit is not tried again
        self.now, self.lock = set(), threading.Lock()

    def active(self):
        with self.lock:
            return bool(self.now)

    def only_checks(self, repo, p):
        key = (repo.folder, p["headRefOid"])
        if key not in self.boxes and (found := only_checks(repo.folder, p["number"], p["headRefOid"])) is not None:
            self.boxes[key] = found
        return self.boxes.get(key, False)

    def show(self, looks, repos, ticks):
        """Take each PR that the app merges off the cards, and start its merge. One that cannot merge keeps its card.
        ticks: the items (<repo>:T-<n>) that plan_tick.py checks now: it merges its own PR."""
        for look, repo in zip(looks, repos):
            ours = {f"done-{t.split(':')[1].lower()}" for t in ticks if t.startswith(f"{repo.name}:")}
            for p in repo.prs or []:
                if not may(p) or p["headRefName"] in ours or not self.only_checks(repo, p):
                    continue
                card = next((c for c in look["cards"] if c["url"].lower() == p["url"].lower()), None)
                if p["mergeable"] == "CONFLICTING" and not card:
                    continue  # an agent corrects it now (conflicts.py)
                if why := self.cannot(repo, p):
                    self.tell(repo, p, why)
                    continue
                look["cards"] = [c for c in look["cards"] if c is not card]
                if passed(repo, p):
                    self.start(repo, p)

    def cannot(self, repo, p):
        """Why the PR goes back to the owner, or "" while the app can still merge it."""
        key, sha = (repo.name, p["number"]), p["headRefOid"]
        said = checks(p)
        if self.since.get(key, (None,))[0] != sha or said == "running":
            self.since[key] = (sha, time.monotonic())
        if (repo.common / plan_pr.OFF).exists():
            return f"Auto-merge is off (.git/{plan_pr.OFF})."
        if p["mergeable"] == "CONFLICTING":
            return "It has a conflict with main."
        if said == "failed":
            return "Its checks failed."
        if self.refused.get(key, (None,))[0] == sha:
            return f"The merge failed: {self.refused[key][1]}"
        with self.lock:
            if key in self.now:
                return ""
        if said != "running" and time.monotonic() - self.since[key][1] > LIMIT:
            return f"GitHub did not let it merge for {LIMIT // 60} minutes: no check passed, or GitHub does not say that it can merge."
        return ""

    def tell(self, repo, p, why):
        """One time for each commit of the PR, also after a new start of the app."""
        name = f"{repo.name}#{p['number']}"
        if self.told.get(name) == p["headRefOid"]:
            return
        self.told[name] = p["headRefOid"]
        write_json(self.file, self.told)
        self.say(f"PR #{p['number']} of {repo.name} only checks a box in plan.md, but the app does not merge it. {why} {p['url']}")

    def start(self, repo, p):
        key = (repo.name, p["number"])
        with self.lock:
            if key in self.now:
                return
            self.now.add(key)
        threading.Thread(target=self.merge, args=(repo, p["number"], p["headRefOid"]), daemon=True).start()

    def merge(self, repo, number, sha):
        key = (repo.name, number)
        try:
            with plan_tick.ONE:  # one change of a plan at a time
                prs = open_prs(repo.github)  # it can be a draft now, or have a failed check
                p = next((p for p in prs or [] if p["number"] == number), None)
                if p and p["headRefOid"] == sha and may(p) and passed(repo, p) and only_checks(repo.folder, number, sha):  # read it again: no cache here
                    merged, why = plan_pr.merge({"number": number, "headRefOid": sha, "files": [{"path": "plan.md"}]}, repo.folder, timeout=0)
                    if not merged and "checks: not done" not in why:
                        self.refused[key] = (sha, why)
                repo.refresh()  # else the merged PR shows as a card for some seconds
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            self.refused[key] = (sha, str(e))
        finally:
            with self.lock:
                self.now.discard(key)
        self.ended()
