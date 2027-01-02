"""What each kind of correction of an open PR has: whose PR it takes, when a branch is in use, the start of its script and the answer of the owner.
conflicts.py and failed_checks.py decide when to start one. One correction runs in a repo at a time, of both kinds together.
"""

import subprocess
import sys
import threading
import types
from pathlib import Path

import conflict_pr
from actions import gh
from contracts import ROOT
from correction import KINDS, WORKS, in_use, state_file
from programs import clean_env
from repos import ITEM_BRANCH, facts
from run_record import read_json, write_json
from waiting import card_of, on_pr

USED, OFF, SOON = "used", "off", "soon"


class Corrections:
    KIND = ""  # a key of correction.KINDS

    def __init__(self, folder, ended, other=None):
        """folder: the output of each correction. ended: called with (repo name, PR number) after one. other: the corrections of the other kind."""
        self.folder, self.ended = Path(folder), ended
        self.shared = other.shared if other else types.SimpleNamespace(now={}, lock=threading.Lock(), deciding=threading.Lock(), me="", started={})  # now: (repo, PR) -> its kind. deciding: one answer of the owner at a time. started: (repo, PR) -> (the repo, the process, its kind) of each correction that this app started
        self.now, self.lock = self.shared.now, self.shared.lock
        self.taken = set()  # the repos where a correction ran at the last look
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)

    @property
    def me(self):
        """The GitHub name of the owner."""
        return self.shared.me

    @me.setter
    def me(self, name):
        self.shared.me = name

    def refresh(self):
        if not self.me:
            try:
                self.me = gh("api", "user", "-q", ".login").lower()
            except (OSError, ValueError, subprocess.TimeoutExpired):
                pass  # no network: the next look asks again, and nothing starts

    def mine(self, repo):
        """The open PRs that this app can correct."""
        if repo.only_look() or not self.me or repo.github.split("/")[0].lower() != self.me:
            return []
        return [p for p in repo.prs or [] if not p.get("isCrossRepository", True) and p.get("baseRefName") == "main" and ((p.get("author") or {}).get("login") or "").lower() == self.me]

    def works(self, repo, number, state, kind=None):
        kind = kind or self.KIND
        with self.lock:
            if self.now.get((repo.name, number)) == kind:
                return True
        if state.get("state") != WORKS or not state.get("pid"):
            return False
        said = subprocess.run(["ps", "-o", "command=", "-p", str(state["pid"])], capture_output=True, text=True).stdout  # the app started again in the meantime
        return KINDS[kind] in said

    def running(self, repo):
        """True when a correction of this repo runs, also one that started before the app started again."""
        with self.lock:
            if any(name == repo.name for name, _ in self.now):
                return True
        return any(self.works(repo, f.stem, read_json(f) or {}, kind) for kind in KINDS for f in (repo.common / "shipit" / kind).glob("*.json"))

    def used(self, repo, rows, p, chats, runs, cards=()):
        """True when a chat or a run works on the branch of the PR."""
        number, branch = p["number"], p["headRefName"]
        item = ITEM_BRANCH.match(branch)
        tid = f"T-{item[1]}" if item and item[1] else None
        folders = {str(Path(f).resolve()) for f in [*conflict_pr.folders(repo.folder, branch), *conflict_pr.rebasing(repo.folder, branch)]}
        url = p["url"].lower()
        items = {tid, f"pr-{number}", *(x["item"] for x in cards if x["repo"] == repo.name and x["url"].lower() == url)} - {None}
        return (repo.name, str(number)) in runs or any(r["item"] == tid and r["group"] == "works" for r in rows) or any(
            str(Path(c["cwd"]).resolve()) in folders or on_pr(c, repo.name, number) or c["repo"] == repo.name and c["item"] in items or (card_of(c, cards) or {}).get("url", "").lower() == url  # the card of a plan in another repo
            for c in chats)

    def free(self, repo, look, p, chats, runs, cards):
        """(kind, why) of a PR that needs a correction: USED when a run or a chat works on its branch, OFF when the branch is in use on this Mac, else SOON."""
        item = ITEM_BRANCH.match(p["headRefName"])
        tid = f"T-{item[1]}" if item and item[1] else None
        if any(r["item"] == tid and r["group"] == "works" for r in look["rows"]):
            return USED, tid  # the item of a row of shipit, which shows the agents
        if self.used(repo, look["rows"], p, chats, runs, cards):
            return USED, ""
        if reason := in_use(repo.folder, p["headRefName"]):
            return OFF, f"The app does not correct it now: {reason}."
        return SOON, ""

    @staticmethod
    def card(look, repo, p, cards, state):
        """The card of the PR. A PR with none gets one."""
        card = cards.get(p["url"].lower())
        if not card:
            card = {**repo.card(f"pr-{p['number']}", p["title"], {"state": state, "detail": p["url"]}), "id": f"{repo.name}:pr-{p['number']}", "pr": facts(p)}
            look["cards"].append(card)
        return card

    def start(self, repo, number):
        if repo.only_look():
            raise ValueError("The app only looks at this repo")
        key = (repo.name, number)
        with self.lock:
            if any(name == repo.name for name, _ in self.now):
                raise ValueError(f"An agent already corrects a PR in {repo.name}")
            with (self.folder / f"{repo.name}-{number}.log").open("w") as out:
                p = subprocess.Popen([sys.executable, str(ROOT / "skills" / "shipit" / KINDS[self.KIND]), str(number)], cwd=repo.folder, env=clean_env(), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
            self.now[key] = self.KIND
            self.shared.started[key] = (repo, p, self.KIND)
        threading.Thread(target=self.follow, args=(key, p), daemon=True).start()

    def follow(self, key, p):
        p.wait()
        with self.lock:
            self.now.pop(key, None)
            self.shared.started.pop(key, None)
        self.ended(*key)

    def answer(self, repo, number, text, rows, chats, runs, cards):
        """The owner decided, or wants one more try (no text). The next agent gets each answer that the owner gave for this PR."""
        later = "Send your answer again when it is done" if text else "Try again when it is done"
        with self.shared.deciding:
            if repo.only_look():
                raise ValueError("The app only looks at this repo")
            p = next((p for p in self.mine(repo) if p["number"] == number), None)
            if p and self.used(repo, rows, p, chats, runs, cards):
                raise ValueError(f"A chat or a run works on the branch of this PR. {later}")
            if self.running(repo):
                raise ValueError(f"An agent corrects a PR in {repo.name} now. {later}")
            file = state_file(repo.common, number, self.KIND)
            state = read_json(file) or {}
            if text:
                write_json(file, {**state, "answers": [*state.get("answers", []), {"question": state.get("text", ""), "answer": text}]})
            self.start(repo, number)

    def starting(self):
        """True when a correction of either kind did not yet write that it works. A restart before that could start it two times."""
        with self.lock:
            started = list(self.shared.started.items())
        return any((read_json(state_file(repo.common, number, kind)) or {}).get("pid") != p.pid for (_, number), (repo, p, kind) in started if p.poll() is None)
