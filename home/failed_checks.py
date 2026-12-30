"""Decides when the app corrects the failed checks of an open PR, and what the owner sees of it. checks_pr.py does the work in its own process.

The first read of the PRs that shows a failed check starts one agent, one time for each commit. After TRIES corrections in a row with no pass, the PR waits for the owner.
Only a usage limit is different: it starts again after the limit, and it is no try. Only PRs of the owner, from a branch in a repo of the owner. A PR with a conflict is for conflicts.py first.
"""

import time

import drafts
import usage_stop
from checks import rollup_state
from correction import CORRECTED, FAILED, WORKS, in_use, state_file
from corrections import USED, Corrections
from repos import ITEM_BRANCH
from run_record import read_json, write_json

TRIES = 2
SHOWS = 600  # seconds that GitHub can take to show the commit of a correction
SOON, LATER, WAIT, OFF = "soon", "later", "wait", "off"
WORDS = {WORKS: "an agent corrects its failed check", SOON: "its failed check is corrected soon"}  # the rows under Working


class CheckFixes(Corrections):
    KIND = "checks"

    def __init__(self, folder, ended, other):
        super().__init__(folder, ended, other)
        self.asked = {}  # (repo, PR) -> the read of the PRs that started its last correction: one start for each read

    def about(self, repo, look, p, chats, runs, cards):
        """(kind, why) of a PR, or None when there is nothing to do or to show. cards: the cards of all repos."""
        number, branch = p["number"], p["headRefName"]
        file = state_file(repo.common, number, self.KIND)
        state = read_json(file) or {}
        if self.works(repo, number, state):
            return WORKS, ""
        if state.get("tries") and rollup_state(p["statusCheckRollup"]) == "passed":
            write_json(file, {**state, "tries": 0})  # the count starts again
            return None
        failed, _, unknown = drafts.failures(repo.folder, p["statusCheckRollup"])
        if not (failed or unknown) or repo.mergeable.get((number, p["headRefOid"]), p["mergeable"]) == "CONFLICTING":  # GitHub can say UNKNOWN for a time
            return None
        kind, stopped = state.get("state"), (repo.common / "shipit" / "wave-stop").exists()
        if state.get("head") == p["headRefOid"] and kind in (CORRECTED, FAILED, WORKS):
            if kind == CORRECTED:  # GitHub does not show the new commit yet. Later, somebody removed it from the branch: nothing corrects the check
                return (WORKS, "") if time.time() - state.get("pushed", 0) < SHOWS else None
            again = state.get("limit")
            if not again:
                return FAILED, state["text"] or "it stopped before its end"
            if time.time() < again and not stopped:
                return LATER, f"Your usage limit is reached. The app corrects it by itself after {usage_stop.clock(again)}."
        elif failed and state.get("tries", 0) >= TRIES:  # an unknown check uses up no try: it can be a draft gate
            names = ", ".join(str(r.get("name") or r.get("context")) for r in failed)
            return FAILED, f"{TRIES} corrections in a row did not make the checks pass. Failed now: {names}"
        if stopped:
            return OFF, "You pressed Stop in this repo, so the app does not correct it."
        if unknown:  # GitHub gave no steps: the check can be a draft gate
            return WAIT, "GitHub does not say yet why the check failed. The app asks again."
        item = ITEM_BRANCH.match(branch)
        tid = f"T-{item[1]}" if item and item[1] else None
        if any(r["item"] == tid and r["group"] == "works" for r in look["rows"]):
            return USED, tid
        if self.used(repo, look["rows"], p, chats, runs, cards):
            return USED, ""
        if reason := in_use(repo.folder, branch):
            return OFF, f"The app does not correct it now: {reason}."
        return SOON, ""

    def show(self, looks, repos, chats, runs):
        """Put each PR with a failed check under Working, or on a card with the reason. Return the (repo name, PR number) that can start."""
        free, self.taken = [], {repo.name for repo in repos if self.running(repo)}
        every = [c for look in looks for c in look["cards"]]
        cards = {c["url"].lower(): c for c in every if c["url"]}
        for look, repo in zip(looks, repos):
            for p in self.mine(repo):
                card = cards.get(p["url"].lower())
                found = self.about(repo, look, p, chats, runs, every)
                if not found:
                    if card and (files := (state := read_json(state_file(repo.common, p["number"], self.KIND)) or {}).get("files")):
                        card["fixed"] = {"files": files, "code": state.get("code", [])}
                    continue
                kind, why = found
                if kind == USED:  # why: the item of a row of shipit, which shows the agents
                    if why and card:
                        card["works"] = True
                    continue
                if kind in WORDS:
                    if card:
                        card["works"] = True
                    look["rows"].append({"item": f"pr-{p['number']}", "name": p["title"], "group": "works", "word": WORDS[kind], "kind": self.KIND})
                    if kind == SOON and self.asked.get((repo.name, p["number"])) != repo.read:
                        free.append((repo.name, p["number"]))
                    continue
                card = self.card(look, repo, p, cards, "PR, CI failed")
                card.update(state="PR, CI failed", step="", checkfix={"kind": kind, "text": why})
        return free

    def due(self, free):
        """The (repo name, PR number) to start now: at most one for each repo, of both kinds of correction."""
        out = {}
        with self.lock:
            busy = self.taken | {name for name, _ in self.now}
        for key in free:
            if key[0] not in busy:
                out.setdefault(key[0], key)
        return list(out.values())

    def start(self, repo, number):
        super().start(repo, number)
        self.asked[(repo.name, number)] = repo.read
