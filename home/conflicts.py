"""Decides when the app corrects the conflict of an open PR with main, and what the owner sees of it. conflict_pr.py does the work in its own process.

One start for each pair of commits (the PR and main), so a correction that fails never repeats. Only a usage limit is different: it starts again after the limit. Only PRs of the owner, from a branch in a repo of the owner.
"""

import subprocess
import time

import usage_stop
from conflict_pr import automatic
from correction import CORRECTED, FAILED, QUESTION, WORKS, in_use, state_file
from corrections import USED, Corrections
from repos import ITEM_BRANCH, git
from run_record import read_json
from shell import Stop
from waiting import card_of

CALM = 60  # seconds that a conflict stays the same before a start: the owner can merge more, or press Stop
SOON, LATER, OFF = "soon", "later", "off"
WORDS = {WORKS: "an agent corrects its conflict with main", SOON: "its conflict with main is corrected soon"}  # the rows under Working


class Conflicts(Corrections):
    KIND = "conflicts"

    def __init__(self, folder, ended, other=None):
        super().__init__(folder, ended, other)
        self.seen, self.same = {}, {}  # (repo, PR) -> (its commits, since when), and (repo, PR) -> (its commits, its conflicts)

    def same_conflict(self, repo, p, main, state):
        """True when only main moved, and the conflict is still the one that the owner has a question about."""
        key, pair = (repo.name, p["number"]), (p["headRefOid"], main)
        if self.same.get(key, (None,))[0] != pair:
            try:
                self.same[key] = (pair, automatic(repo.folder, *pair)[1])
            except (Stop, OSError, subprocess.TimeoutExpired):
                return False
        return self.same[key][1] == state.get("same")

    def about(self, repo, look, p, chats, runs, cards):
        """(kind, why) of a PR with a conflict. cards: the cards of all repos. chats: the chats of the app that work now, or that ended with a question. runs: the runs of shipit for one PR."""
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
                if time.time() < again and not (repo.common / "shipit" / "wave-stop").exists():
                    return LATER, f"Your usage limit is reached. The app corrects it by itself after {usage_stop.clock(again)}."
        if (repo.common / "shipit" / "wave-stop").exists():
            return OFF, "You pressed Stop in this repo, so the app does not correct it."
        item = ITEM_BRANCH.match(branch)
        tid = f"T-{item[1]}" if item and item[1] else None
        if any(r["item"] == tid and r["group"] == "works" for r in look["rows"]):
            return USED, tid
        if self.used(repo, look["rows"], p, chats, runs, cards):
            return USED, ""
        if reason := in_use(repo.folder, branch):
            return OFF, f"The app does not correct it now: {reason}."
        return SOON, ""

    # ------------------------------------------------------------ what the owner sees

    def show(self, looks, repos, chats, runs):
        """Put each PR with a conflict where it belongs: under Working, or on a card with the reason. Return {(repo, PR): its commits} of the PRs that can start."""
        free, self.taken = {}, {repo.name for repo in repos if self.running(repo)}
        every = [c for look in looks for c in look["cards"]]
        cards = {c["url"].lower(): c for c in every if c["url"]}
        for look, repo in zip(looks, repos):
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
                if p["mergeable"] != "CONFLICTING" and not (p["mergeable"] == "UNKNOWN" and card and card["pr"] and card["pr"]["conflict"]):
                    if card and (files := (state := read_json(state_file(repo.common, p["number"])) or {}).get("files")):
                        card["corrected"] = {"files": files, "code": state.get("code", [])}
                    continue
                kind, why = self.about(repo, look, p, chats, runs, every)
                if kind == USED:  # why: the item of a row of shipit, which shows the agents
                    if why and card:
                        card["works"] = True
                    continue
                if kind in WORDS:
                    if card:
                        card["works"] = True
                    look["rows"].append({"item": f"pr-{p['number']}", "name": p["title"], "group": "works", "word": WORDS[kind]})
                    if kind == SOON and p["mergeable"] == "CONFLICTING":
                        free[(repo.name, p["number"])] = [p["headRefOid"], git(repo.folder, "rev-parse", "-q", "--verify", "origin/main")]
                    continue
                card = self.card(look, repo, p, cards, "PR, conflict")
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
