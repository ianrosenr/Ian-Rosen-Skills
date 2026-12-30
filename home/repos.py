"""What shipit does in each repo, and what waits for the owner. It only reads: files of the repo, and the open PRs on GitHub."""

import calendar
import json
import re
import subprocess
import time
from contextlib import suppress
from pathlib import Path

import drafts
import owner_guides
import stored_check
from ahead import owner_tasks
from board import YOURS, BAD, stage
from checks import rollup_state
from plan_md import find_wave, parse_plan
from run_lock import lock_path
from run_record import read_json
from wave_report import DONE, PULL, WAITS, kind, next_step, to_check

LINE = re.compile(r"(?m)^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?: [+-]\d{4})?) (\S+): ")
STATE = re.compile(r"([^:]+): (.*)", re.S)
ITEM_BRANCH = re.compile(r"(?:t-(\d+)-|(plan-chunk-\d+)$)")
ASKED = re.compile(r"/irs:implementme (T-\d+)(?: plan=(\S+))?`? in (/.+?)(?:;|\.|\)|$)", re.M)
FIELDS = "number,title,url,headRefName,headRefOid,additions,deletions,changedFiles,mergeable,statusCheckRollup,body,isDraft,author,isCrossRepository,baseRefName"


def has_plan(folder):
    """A Mac also finds a PLAN.md, which is another file."""
    return "plan.md" in (f.name for f in folder.iterdir())


def find_repos(root, file=None):
    """The repos in the folder that have a plan.md, and each repo that the owner wrote in the file (one folder per line, `#` for a comment). A worktree has no .git folder, so it does not count."""
    lines = file.read_text().splitlines() if file and file.exists() else []
    typed = {Path(x.strip()).expanduser().resolve() for x in lines if x.strip() and not x.strip().startswith("#")}
    return sorted({p for p in Path(root).resolve().iterdir() if (p / ".git").is_dir() and has_plan(p)} | {p for p in typed if (p / ".git").is_dir()})


def git(folder, *args):
    r = subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True, timeout=20)
    return r.stdout.strip() if r.returncode == 0 else ""


def default_branch(repo):
    return git(repo.folder, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").removeprefix("origin/") or "main"


def github_name(folder):
    """owner/name, from the address of origin."""
    m = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", git(folder, "remote", "get-url", "origin"))
    return m[1] if m else ""


def open_prs(repo):
    """All open PRs, or None when GitHub did not answer."""
    try:
        r = subprocess.run(["gh", "pr", "list", "--repo", repo, "--state", "open", "--limit", "200", "--json", FIELDS], capture_output=True, text=True, timeout=30)
        return json.loads(r.stdout) if r.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def merged_prs(repo, tid):
    """The merged PRs with the item in their title, or None when GitHub did not answer."""
    try:
        r = subprocess.run(["gh", "pr", "list", "--repo", repo, "--state", "merged", "--search", f"{tid} in:title", "--limit", "100",
                            "--json", "title,body,headRefName,baseRefName,isCrossRepository"], capture_output=True, text=True, timeout=30)
        return json.loads(r.stdout) if r.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def checks(pr):
    """The checks of a PR in one word: passed, running, failed or none."""
    return rollup_state(pr.get("statusCheckRollup"))


def running(repo):
    """What the lock file says about the wave that runs for this GitHub repo, or None. It does not take the lock: a wave that starts would see that."""
    record = read_json(lock_path(repo)) if repo else None
    if not record or not record.get("pid"):
        return None
    said = subprocess.run(["ps", "-o", "command=", "-p", str(record["pid"])], capture_output=True, text=True).stdout
    return record if re.search(r"(ship|wave|roles)\.py", said) else None  # another program can have the number of a wave that ended


def seconds(text):
    for form in ("%Y-%m-%d %H:%M:%S %z", "%Y-%m-%d %H:%M %z", "%Y-%m-%d %H:%M:%S"):
        try:
            when = time.strptime(text, form)
        except ValueError:
            continue
        return time.mktime(when) if when.tm_gmtoff is None else calendar.timegm(when) - when.tm_gmtoff
    return 0


def log_states(text, since):
    """{item: (state, detail, its time in seconds)} of the run that started at `since`: the last line of each item in wave.log. A detail can have more than one line."""
    out, marks = {}, list(LINE.finditer(text))
    for m, after in zip(marks, [*marks[1:], None]):
        said = STATE.match(text[m.end():after.start() if after else len(text)].strip())
        if said and seconds(m[1]) >= since:
            out[m[2]] = (said[1], said[2], seconds(m[1]))
    return out


class Repo:
    def __init__(self, folder):
        self.folder, self.name, self.github, self.prs = Path(folder), Path(folder).name, github_name(folder), None
        self.common = self.folder / ".git"
        self.mergeable = {}

    def plan(self):
        """plan.md of main: the owner can have another branch open. No plan.md -> an empty text."""
        return git(self.folder, "show", "origin/main:plan.md") or ((self.folder / "plan.md").read_text() if has_plan(self.folder) else "")

    def refresh(self):
        """Ask GitHub for the PRs and the newest plan.md. No answer -> keep what we know."""
        with suppress(subprocess.TimeoutExpired):
            git(self.folder, "fetch", "-q", "--no-write-fetch-head", "origin", "main")
        if self.github and (prs := open_prs(self.github)) is not None:
            drafts.promote_all(self.folder, self.common, prs)  # a PR of shipit becomes ready when its checks pass
            # Keep the last known value for display only. Automatic actions use the current GitHub state.
            self.mergeable = {(p["number"], p["headRefOid"]): self.mergeable.get((p["number"], p["headRefOid"]), "UNKNOWN")
                              if p["mergeable"] == "UNKNOWN" else p["mergeable"] for p in prs}
            self.prs = prs

    def merged_item(self, tid):
        """The item, when GitHub shows its merged PR: then the app can check its box. Else ValueError with the reason."""
        item = next((i for c in parse_plan(self.plan()) for i in c["items"] if i["id"] == tid), None)
        if not item:
            raise ValueError(f"{self.name}:{tid} is not an item of plan.md")
        if item["owner"]:
            raise ValueError(f"{tid} is a task of the owner. A merged PR does not check it")
        prs = merged_prs(self.github, tid) if self.github else None
        if prs is None:
            raise ValueError(f"GitHub did not answer, so {tid} is not checked. Try again")
        branch = f"t-{tid[2:]}-"
        if not any(p["baseRefName"] == "main" and not p["isCrossRepository"] and p["headRefName"].startswith(branch) and p["title"].startswith(f"{tid}: ")
                   and "plan.md is in " not in (p["body"] or "") for p in prs):  # that PR is of the plan of another repo
            raise ValueError(f"GitHub shows no merged PR of {tid}. It must go to main from a branch `{branch}...` of this repo, with a title that starts with `{tid}: `")
        return {"id": f"{self.name}:{tid}", "repo": self.name, "item": tid, "name": item["name"]}

    def look(self):
        """{name, folder, plan, running, rows, cards}: plan is False when shipit has nothing to build. rows are the items that work, wait, can start or are done."""
        plan = self.plan()
        items = {i["id"]: i for c in parse_plan(plan) for i in c["items"]}
        record = running(self.github)
        result = read_json(self.common / "shipit" / "wave-result.json") or {}
        states = {s["item"]: s for s in result.get("items", [])}
        if record:
            log = self.common / "shipit" / "wave.log"
            for tid, (state, detail, at) in log_states(log.read_text() if log.exists() else "", seconds(record.get("started", ""))).items():
                states[tid] = {"item": tid, "state": state, "detail": detail, "at": at}
        rows, cards = [], []
        for tid, s in states.items():
            if tid in ("wave", "shipit") or s["state"].startswith(("warning", "SECURITY")):
                continue
            name = items.get(tid, {}).get("name") or result.get("titles", {}).get(tid) or tid
            (sign, _), word = stage(s["state"], s["detail"])
            if items.get(tid, {}).get("done") or kind(s["state"]) in DONE:
                rows.append({"item": tid, "name": name, "group": "done", "word": "merged"})
            elif s["state"] in WAITS:
                rows.append({"item": tid, "name": name, "group": "waits", "word": word, "detail": s["detail"]})
            elif sign in (YOURS[0], BAD[0]):
                cards.append(self.card(tid, name, s))
            elif record:
                rows.append({"item": tid, "name": name, "group": "works", "word": word, "detail": s["detail"], "since": s.get("at", 0)})
        have = {c["item"] for c in cards}
        cards += [self.card(i["id"], i["name"], {"item": i["id"], "state": "owner task", "detail": ""}) for i in owner_tasks(plan) if i["id"] not in have]
        busy = {r["item"] for r in rows if r["group"] == "works"}
        if not record:
            seen = {r["item"] for r in rows} | {c["item"] for c in cards}
            rows += [{"item": t, "name": items[t]["name"], "group": "next", "word": "can start"} for t in find_wave(parse_plan(plan))[0] if t not in seen]
        return {"name": self.name, "folder": str(self.folder), "plan": bool(plan), "running": bool(record), "started": (record or {}).get("started", ""), "rows": rows,
                "cards": [c for c in cards if c["item"] not in busy or c["url"]]}  # an open PR keeps its card while an agent works

    def card(self, tid, name, s):
        pull = PULL.search(s["detail"]) if s["state"].startswith(("PR", "plan PR", "docs PR")) else None
        guide = s.get("guide") or (owner_guides.saved(self.common, tid)[0] if s["state"] == "owner task" else None)
        number = re.match(r"#(\d+): ", s["detail"]) if s["state"] in ("plan PR", "docs PR") else None  # shipit names these by number, with the reason why it did not merge
        url = pull[0] if pull else f"https://github.com/{self.github}/pull/{number[1]}" if number else ""
        asked = ASKED.search(s["detail"]) if s["state"] in ("needs you", "andon", "failing") else None
        return {"id": f"{self.name}:{tid}", "repo": self.name, "item": tid, "name": name, "state": s["state"], "step": next_step(s["state"]) or "",
                "detail": "" if url or s["state"] == "owner task" else s["detail"].replace(" | ", "\n\n"), "url": url,
                "check": to_check(s["why"], s.get("gaps", ())) if s.get("why") else s["detail"] if number else "", "test": s.get("test", ""), "guide": guide,
                "questions": {"item": asked[1], "plan": asked[2] or "", "folder": asked[3]} if asked else None, "pr": None}


def join_prs(looks, repos):
    """Give each PR card the facts of GitHub, drop the cards of PRs that are not open any more, and make a card for each other open PR.
    A PR from a fork names no item. A card has `works` when a row of its repo shows the agents of its item, and `away` when the repo of its PR is not in the window."""
    known = {r.github.lower(): r for r in repos if r.prs is not None}
    prs = {p["url"].lower(): p for r in known.values() for p in r.prs}
    listed = {r.github.lower() for r in repos}
    used = set()
    for look in looks:
        kept = []
        for c in look["cards"]:
            url = c["url"].lower()
            if url in prs:
                used.add(url)
                if any(r["item"] == c["item"] and r["group"] == "works" for r in look["rows"]):
                    c["works"] = True
                c["pr"] = pr_facts(prs[url], next(r for r in known.values() if prs[url] in r.prs))
                if c["name"] == c["item"]:  # shipit gave no title
                    c["name"] = prs[url]["title"]
            elif url and PULL.search(url)[1] in known:  # it was merged or closed after the run
                continue
            elif url and PULL.search(url)[1] not in listed:
                c["away"] = True  # no look gets the facts of this PR
            kept.append(c)
        look["cards"] = kept
    for look, repo in zip(looks, repos):
        busy = {r["item"] for r in look["rows"] if r["group"] == "works"}
        for p in repo.prs or []:
            m = ITEM_BRANCH.match(p["headRefName"]) if look["plan"] and not p.get("isCrossRepository", True) else None
            tid = f"pr-{p['number']}" if not m else f"T-{m[1]}" if m[1] else m[2]
            if p["url"].lower() in used:
                continue
            old = next((c for c in look["cards"] if c["item"] == tid and not c["url"] and c["state"] != "owner task"), None)  # the last run did not see this PR, so the PR is newer
            look["cards"] = [c for c in look["cards"] if c is not old]
            card = repo.card(tid, re.sub(r"^T-\d+: ", "", p["title"]), {"state": "plan PR" if m and m[2] else "PR open", "detail": p["url"]})
            look["rows"] = [r for r in look["rows"] if r["item"] != tid or r["group"] == "works"]
            look["cards"].append({**card, "id": old["id"] if old else f"{repo.name}:pr-{p['number']}", "pr": pr_facts(p, repo), **({"works": True} if tid in busy else {})})
    return looks


def pr_facts(p, repo):
    """The facts of a PR, with the files that hold its full check. The text of the PR has only the short proof."""
    checked = stored_check.paths(repo.common, p["number"])
    return {**facts({**p, "mergeable": repo.mergeable.get((p["number"], p["headRefOid"]), p["mergeable"])}), "repo": repo.name, **({"full_check": checked} if checked else {})}


def agents_correct(p):
    """True for the PR of an item: shipit reads its item from the title (CommentBuild in build.py), and stops on each other PR."""
    return bool(re.match(r"T-\d+: ", p["title"]))


def facts(p):
    return {"number": p["number"], "title": p["title"], "sha": p["headRefOid"], "added": p["additions"], "removed": p["deletions"], "files": p["changedFiles"],
            "checks": checks(p), "conflict": None if p["mergeable"] == "UNKNOWN" else p["mergeable"] == "CONFLICTING", "draft": p["isDraft"], "branch": p["headRefName"], "agents": agents_correct(p), "fork": p.get("isCrossRepository", True), "body": p["body"][:30000]}
