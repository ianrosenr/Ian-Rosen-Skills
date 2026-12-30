"""Merges an open PR that only checks boxes in plan.md, when its checks pass. The owner presses nothing, and no run of shipit is necessary.

Owner, 2026-12-27: "merges that just change the plan are always allowed to go without my approval".
The merge is the one of shipit (plan_pr.py): it never uses --admin, and the file `.git/irs-owner-merges` turns it off.
A PR on hold keeps its card, and the app does not merge it.
"""

import re
import subprocess
import threading
import time

import holds
import plan_pr
import plan_tick
from checks import has_ci, runs_on_pr
from plan_md import ITEM, parse_plan, plan_checks
from repos import checks, open_prs
from run_record import read_json, write_json

LIMIT = 600  # seconds that a PR can wait with no check that runs, before it goes back to the owner
PAUSE = 60  # seconds before the next try, after a fetch or a merge try that changed nothing


def read(folder, *args):
    """The output of git with each line end as it is, or None when git failed."""
    r = subprocess.run(["git", *args], cwd=folder, capture_output=True, timeout=20, check=False)
    return r.stdout.decode() if r.returncode == 0 else None


def fetch(folder, ref):
    """True when git got the ref from GitHub."""
    try:
        return read(folder, "fetch", "-q", "--no-write-fetch-head", "origin", ref) is not None
    except (OSError, subprocess.TimeoutExpired):
        return False


def no_other_line(before, after, ids):
    """True when each changed line is the line of a newly checked item, or the status of its chunk. plan_checks() does not see a changed `(pr: ...)` mark."""
    chunks = {c["n"] for c in parse_plan(after) if any(i["id"] in ids for i in c["items"])}
    old, new = before.split("\n"), after.split("\n")
    return len(old) == len(new) and all(
        a == b or ((item := ITEM.match(b)) and item[2] in ids) or ((chunk := re.match(r"### Chunk (\d+):", b)) and int(chunk[1]) in chunks) for a, b in zip(old, new))


def only_checks(folder, sha):
    """True when the commit of the PR only checks boxes in plan.md, seen from its merge base with main. None: git cannot read it now."""
    try:
        base = (read(folder, "merge-base", "origin/main", sha) or "").strip()
        changed = read(folder, "diff", "--raw", "--no-renames", base, sha) if base else None
        if changed is None:
            return None
        rows = [x.split() for x in changed.splitlines()]  # :<old mode> <new mode> <old> <new> <status> <path>
        if len(rows) != 1 or rows[0][4:] != ["M", "plan.md"] or rows[0][0] != f":{rows[0][1]}" or not rows[0][1].startswith("100"):
            return False  # another file, or plan.md is not the same kind of file any more
        before, after = read(folder, "show", f"{base}:plan.md"), read(folder, "show", f"{sha}:plan.md")
        ids = plan_checks(before, after)
        return bool(ids) and no_other_line(before, after, ids)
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
        """file: the commits that the lead chat heard about. say: called with a text for the lead chat.
        ended: called after a merge, a refusal, or when a fetched commit only checks boxes."""
        self.file, self.say, self.ended = file, say, ended
        self.told = read_json(file) or {}  # "<repo>#<PR>" -> its commit
        self.boxes = {}  # (folder, commit) -> only_checks()
        self.fetched = {}  # (folder, commit) -> when its last fetch started
        self.idle = {}  # (repo, PR) -> (its commit, first and last try that changed nothing, why)
        self.since = {}  # (repo, PR) -> (its commit, since when it waits)
        self.refused = {}  # (repo, PR) -> (its commit, why the merge failed). That commit is not tried again
        self.now, self.lock = set(), threading.Lock()

    def active(self):
        with self.lock:
            return bool(self.now)

    def only_checks(self, repo, p):
        """What is known now. A commit that git cannot read yet is fetched in a thread, so look() never waits for the network."""
        key = (repo.folder, p["headRefOid"])
        if key not in self.boxes:
            if (found := only_checks(*key)) is not None:
                self.boxes[key] = found
            elif time.monotonic() - self.fetched.get(key, -PAUSE) >= PAUSE:
                self.fetched[key] = time.monotonic()
                threading.Thread(target=self.fetch_pr, args=(repo.folder, p["number"], p["headRefOid"]), daemon=True).start()
        return self.boxes.get(key, False)

    def fetch_pr(self, folder, number, sha):
        fetch(folder, f"pull/{number}/head")
        if (found := only_checks(folder, sha)) is not None:
            self.boxes[(folder, sha)] = found
            if found:
                self.ended()

    def show(self, looks, repos, ticks):
        """Take each PR that the app merges off the cards, and start its merge. One that cannot merge keeps its card.
        ticks: the items (<repo>:T-<n>) that plan_tick.py checks now: it merges its own PR."""
        for look, repo in zip(looks, repos):
            if repo.only_look():
                continue  # no fetch and no merge there
            ours = {f"done-{t.split(':')[1].lower()}" for t in ticks if t.startswith(f"{repo.name}:")}
            for p in repo.prs or []:
                if not may(p) or p["headRefName"] in ours or not self.only_checks(repo, p):
                    continue
                if holds.find(repo.common, number=p["number"], branch=p["headRefName"]):
                    continue  # its card stays, and held.py shows the hold on it
                card = next((c for c in look["cards"] if c["url"].lower() == p["url"].lower()), None)
                if p["mergeable"] == "CONFLICTING" and not card:
                    continue  # an agent corrects it now (conflicts.py)
                ready = passed(repo, p)
                if not ready:  # it waits for GitHub: the limit of the tries does not count this time
                    self.idle.pop((repo.name, p["number"]), None)
                if why := self.cannot(repo, p):
                    self.tell(repo, p, why)
                    continue
                tried, first, last, why = self.idle.get((repo.name, p["number"]), (None, 0, 0, ""))
                if tried != p["headRefOid"]:
                    look["cards"] = [c for c in look["cards"] if c is not card]
                elif time.monotonic() - first > LIMIT:  # it shows again, and the app still tries
                    self.tell(repo, p, f"The app could not merge it for {LIMIT // 60} minutes: {why}")
                else:
                    look["cards"] = [c for c in look["cards"] if c is not card]
                if ready and (tried != p["headRefOid"] or time.monotonic() - last >= PAUSE):
                    self.start(repo, p)

    def cannot(self, repo, p):
        """Why the PR goes back to the owner, or "" while the app can still merge it."""
        key, sha = (repo.name, p["number"]), p["headRefOid"]
        said = checks(p)
        off = (repo.common / plan_pr.OFF).exists()
        if self.since.get(key, (None,))[0] != sha or said in ("running", "failed") or off or p["mergeable"] == "CONFLICTING":
            self.since[key] = (sha, time.monotonic())  # the limit counts from the end of such a cause
        if off:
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
        if said != "running" and time.monotonic() - self.since[key][1] > LIMIT and not passed(repo, p):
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
        nothing, changed = "", False  # nothing: why this try changed nothing. A later try can work
        try:
            with plan_tick.ONE:  # one change of a plan at a time
                prs = open_prs(repo.github)  # it can be a draft now, or have a failed check
                p = next((p for p in prs or [] if p["number"] == number), None)
                if prs is None:
                    nothing = "GitHub did not answer."
                elif not (p and p["headRefOid"] == sha and may(p) and passed(repo, p)):
                    nothing = "GitHub does not show it as ready to merge."
                elif not fetch(repo.folder, "+refs/heads/main:refs/remotes/origin/main"):  # an old main hides a line that the PR takes back
                    nothing = "git could not fetch main."
                elif (found := only_checks(repo.folder, sha)) is None:  # read it again: no cache here
                    nothing = "git could not read its commit."
                elif not found:
                    self.boxes[(repo.folder, sha)], changed = False, True  # main moved: the owner decides
                else:
                    merged, why = plan_pr.merge({"number": number, "headRefName": p["headRefName"], "headRefOid": sha, "files": [{"path": "plan.md"}]}, repo.folder, timeout=0)
                    if not merged and "checks: not done" in why:
                        nothing = "Its checks are not done."
                    else:
                        changed = True
                        if not merged and ": on hold: " not in why:  # after the hold ends, the app tries this commit again
                            self.refused[key] = (sha, why)
                repo.refresh()  # else the merged PR shows as a card for some seconds
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            self.refused[key], changed = (sha, str(e)), True
        finally:
            if nothing:
                now, (tried, first) = time.monotonic(), self.idle.get(key, (None, 0))[:2]
                self.idle[key] = (sha, first if tried == sha else now, now, nothing)
            else:
                self.idle.pop(key, None)
            with self.lock:
                self.now.discard(key)
        if changed:  # else the watch loop asks GitHub again at once, and starts this again
            self.ended()
