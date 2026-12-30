"""Decides when the app corrects the conflict of an open PR with main, and what the owner sees of it. conflict_pr.py does the work in its own process.

One start for each pair of commits (the PR and main), so a correction that fails never repeats. Only a usage limit is different: it starts again after the limit. Only PRs of the owner, from a branch in a repo of the owner.
"""

import subprocess
import sys
import threading
import time
from pathlib import Path

import conflict_pr
import usage_stop
from actions import gh
from conflict_pr import CORRECTED, FAILED, QUESTION, WORKS, automatic, in_use, state_file
from contracts import ROOT
from programs import clean_env
from repos import ITEM_BRANCH, facts, git
from run_record import read_json, write_json
from shell import Stop

SCRIPT = ROOT / "skills" / "shipit" / "conflict_pr.py"
CALM = 60  # seconds that a conflict stays the same before a start: the owner can merge more, or press Stop
SOON, OFF, USED = "soon", "off", "used"
WORDS = {WORKS: "an agent corrects its conflict with main", SOON: "its conflict with main is corrected soon"}  # the rows under Working


class Conflicts:
    def __init__(self, folder, ended):
        """folder: the output of each correction. ended: called with (repo name, PR number) after a correction."""
        self.folder, self.ended, self.now, self.lock = Path(folder), ended, {}, threading.Lock()
        self.me = ""  # the GitHub name of the owner
        self.taken = set()  # the repos where a correction ran at the last look
        self.seen, self.same = {}, {}  # (repo, PR) -> (its commits, since when), and (repo, PR) -> (its commits, its conflicts)
        self.deciding = threading.Lock()  # one answer of the owner at a time: two at once would start two agents
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)

    def refresh(self):
        if not self.me:
            try:
                self.me = gh("api", "user", "-q", ".login").lower()
            except (OSError, ValueError, subprocess.TimeoutExpired):
                pass  # no network: the next look asks again, and nothing starts

    # ------------------------------------------------------------ what is so now

    def mine(self, repo):
        """The open PRs that this app can correct."""
        if repo.only_look() or not self.me or repo.github.split("/")[0].lower() != self.me:
            return []
        return [p for p in repo.prs or [] if not p.get("isCrossRepository", True) and p.get("baseRefName") == "main" and ((p.get("author") or {}).get("login") or "").lower() == self.me]

    def works(self, repo, number, state):
        with self.lock:
            if (repo.name, number) in self.now:
                return True
        if state.get("state") != WORKS or not state.get("pid"):
            return False
        said = subprocess.run(["ps", "-o", "command=", "-p", str(state["pid"])], capture_output=True, text=True).stdout  # the app started again in the meantime
        return "conflict_pr.py" in said

    def running(self, repo):
        """True when a correction of this repo runs, also one that started before the app started again."""
        with self.lock:
            if any(name == repo.name for name, _ in self.now):
                return True
        return any(self.works(repo, f.stem, read_json(f) or {}) for f in (repo.common / "shipit" / "conflicts").glob("*.json"))

    def used(self, repo, rows, p, chats, runs, cards=()):
        """True when a chat or a run works on the branch of the PR."""
        number, branch = p["number"], p["headRefName"]
        item = ITEM_BRANCH.match(branch)
        tid = f"T-{item[1]}" if item and item[1] else None
        folders = {str(Path(f).resolve()) for f in [*conflict_pr.folders(repo.folder, branch), *conflict_pr.rebasing(repo.folder, branch)]}
        return (repo.name, str(number)) in runs or any(r["item"] == tid and r["group"] == "works" for r in rows) or any(str(Path(c["cwd"]).resolve()) in folders or c["repo"] == repo.name and c["item"] in ({tid, f"pr-{number}", *(x["item"] for x in cards if x["url"].lower() == p["url"].lower())} - {None}) for c in chats)

    def same_conflict(self, repo, p, main, state):
        """True when only main moved, and the conflict is still the one that the owner has a question about."""
        key, pair = (repo.name, p["number"]), (p["headRefOid"], main)
        if self.same.get(key, (None,))[0] != pair:
            try:
                self.same[key] = (pair, automatic(repo.folder, *pair)[1])
            except (Stop, OSError, subprocess.TimeoutExpired):
                return False
        return self.same[key][1] == state.get("same")

    def about(self, repo, look, p, chats, runs):
        """(kind, why) of a PR with a conflict. chats: the chats of the app that work now, or that ended with a question. runs: the runs of shipit for one PR."""
        number, branch = p["number"], p["headRefName"]
        state, main = read_json(state_file(repo.common, number)) or {}, git(repo.folder, "rev-parse", "-q", "--verify", "origin/main")
        if self.works(repo, number, state):
            return WORKS, ""
        kind = state.get("state")
        if state.get("head") == p["headRefOid"]:
            if kind == CORRECTED and state.get("main") == main:
                return WORKS, ""  # GitHub does not show the result yet
            if kind == QUESTION and (state["main"] == main or self.same_conflict(repo, p, main, state)):
                return QUESTION, state["text"]
            if kind in (FAILED, WORKS) and state["main"] == main:
                again = usage_stop.again(state["text"])
                if not again:
                    return FAILED, state["text"] or "it stopped before its end"
                if time.time() < again:
                    return OFF, f"Your usage limit is reached. The app corrects it by itself after {usage_stop.clock(again)}."
        if (repo.common / "shipit" / "wave-stop").exists():
            return OFF, "You pressed Stop in this repo, so the app does not correct it."
        item = ITEM_BRANCH.match(branch)
        tid = f"T-{item[1]}" if item and item[1] else None
        if any(r["item"] == tid and r["group"] == "works" for r in look["rows"]):
            return USED, tid
        if self.used(repo, look["rows"], p, chats, runs, look["cards"]):
            return USED, ""
        if reason := in_use(repo.folder, branch):
            return OFF, f"The app does not correct it now: {reason}."
        return SOON, ""

    # ------------------------------------------------------------ what the owner sees

    def show(self, looks, repos, chats, runs):
        """Put each PR with a conflict where it belongs: under Working, or on a card with the reason. Return {(repo, PR): its commits} of the PRs that can start."""
        free, self.taken = {}, {repo.name for repo in repos if self.running(repo)}
        for look, repo in zip(looks, repos):
            cards = {c["url"].lower(): c for c in look["cards"] if c["url"]}
            for p in repo.prs or []:  # a run of shipit saw a conflict that is not there any more
                if (c := cards.get(p["url"].lower())) and c["state"] == "PR, conflict" and p["mergeable"] != "CONFLICTING":
                    c.update(state="PR open", step="")
                elif c and c["state"] == "PR open" and p["mergeable"] == "CONFLICTING" and repo.only_look():  # mine() leaves it to the owner
                    c.update(state="PR, conflict", step="")
            if repo.only_look():  # an old run of shipit can say that the app corrects it, also when GitHub does not answer
                for c in look["cards"]:
                    if c["state"] == "PR, conflict":
                        c["step"] = ""
            for p in self.mine(repo):
                card = cards.get(p["url"].lower())
                if p["mergeable"] != "CONFLICTING":
                    if card and (files := (state := read_json(state_file(repo.common, p["number"])) or {}).get("files")):
                        card["corrected"] = {"files": files, "code": state.get("code", [])}
                    continue
                kind, why = self.about(repo, look, p, chats, runs)
                if kind == USED:  # the card stays, so the PR is in the window. why: the item of a row of shipit, which names it in place of the card
                    if why:
                        look["cards"] = [c for c in look["cards"] if c is not card]
                    continue
                if kind in WORDS:
                    look["cards"] = [c for c in look["cards"] if c is not card]
                    look["rows"].append({"item": f"pr-{p['number']}", "name": p["title"], "group": "works", "word": WORDS[kind]})
                    if kind == SOON:
                        free[(repo.name, p["number"])] = [p["headRefOid"], git(repo.folder, "rev-parse", "-q", "--verify", "origin/main")]
                    continue
                if not card:
                    card = {**repo.card(f"pr-{p['number']}", p["title"], {"state": "PR, conflict", "detail": p["url"]}), "id": f"{repo.name}:pr-{p['number']}", "pr": facts(p)}
                    look["cards"].append(card)
                options = (read_json(state_file(repo.common, p["number"])) or {}).get("options", []) if kind == QUESTION else []
                card.update(state="PR, conflict", step="", conflict={"kind": kind, "text": why, "options": options})
        self.seen = {k: v for k, v in self.seen.items() if k in free}
        return free

    # ------------------------------------------------------------ the start

    def due(self, free):
        """The (repo name, PR number) to start now: at most one for each repo, because each correction is an agent."""
        out = {}
        with self.lock:
            busy = self.taken | {name for name, _ in self.now}
        for key, pair in free.items():
            if self.seen.get(key, (None,))[0] != pair:
                self.seen[key] = (pair, time.monotonic())
            if key[0] not in busy and time.monotonic() - self.seen[key][1] >= CALM:
                out.setdefault(key[0], key)
        return list(out.values())

    def start(self, repo, number):
        key = (repo.name, number)
        with self.lock:
            if any(name == repo.name for name, _ in self.now):
                raise ValueError(f"An agent already corrects a conflict in {repo.name}")
            with (self.folder / f"{repo.name}-{number}.log").open("w") as out:
                p = subprocess.Popen([sys.executable, str(SCRIPT), str(number)], cwd=repo.folder, env=clean_env(), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
            self.now[key] = p
        threading.Thread(target=self.follow, args=(key, p), daemon=True).start()

    def follow(self, key, p):
        p.wait()
        with self.lock:
            self.now.pop(key, None)
        self.ended(*key)

    def answer(self, repo, number, text, rows, chats, runs, cards):
        """The owner decided, or wants one more try (no text). The next agent gets each answer that the owner gave for this PR."""
        later = "Send your answer again when it is done" if text else "Try again when it is done"
        with self.deciding:
            p = next((p for p in self.mine(repo) if p["number"] == number), None)
            if p and self.used(repo, rows, p, chats, runs, cards):
                raise ValueError(f"A chat or a run works on the branch of this PR. {later}")
            if self.running(repo):
                raise ValueError(f"An agent corrects a conflict in {repo.name} now. {later}")
            file = state_file(repo.common, number)
            state = read_json(file) or {}
            if text:
                write_json(file, {**state, "answers": [*state.get("answers", []), {"question": state.get("text", ""), "answer": text}]})
            self.start(repo, number)

    def active(self):
        with self.lock:
            return bool(self.now)
