"""Decides when the app starts shipit by itself: an item can build, and nothing in the repo waits for a yes of the owner first.

One start for each state of the repo (the commit of main and the items that can build), so a run that changes nothing never repeats.
A failed item can build again when its plan is corrected. The state then also has the hash of that plan.
Only a usage limit is different: the run starts again one time after each limit.
"""

import time
from pathlib import Path

import usage_stop
from ahead import Builds
from plan_md import find_wave, parse_plan
from repos import ITEM_BRANCH, git
from run_record import read_json, write_json
from wave import LIMIT

CALM = 60  # seconds that the state stays the same before a start: the owner can merge more, or press Stop


class AutoStart:
    def __init__(self, file):
        self.file = Path(file)
        self.tried = read_json(self.file) or {}  # repo name -> [*the state of its last start by the app, the end of the usage limit after which it started, or 0]
        self.seen = {}  # repo name -> (its state, since when)
        self.last_limit = {}  # repo name -> the end of its usage limit at the last look, or 0

    def hold(self, repo, look, busy=()):
        """Why the app starts nothing in this repo now, in words for the owner, or an empty string."""
        if (repo.common / "shipit" / "wave-stop").exists():
            return "you stopped shipit, press Build"
        if (repo.common / "irs-approve-plans").exists() or (repo.common / "irs-review").is_file():
            return "approve-plans is on, press Build"  # a start approves each plan that waits
        if any(c["state"] == "PR closed" for c in look["cards"]):
            return "you closed a PR, and Build makes it again"
        if repo.prs is None:
            return "GitHub does not answer"
        if len(self.with_pr(repo)) >= LIMIT:
            return f"{LIMIT} PRs wait for you"
        limit = self.last_limit[repo.name] = self.limit(repo, look)
        if time.time() < limit:
            return f"your usage limit is reached. It goes on by itself after {usage_stop.clock(limit)}"
        if self.repeats(repo, self.state(repo, look, busy), busy):
            return "the last run did not build it, press Build"
        return ""

    def repeats(self, repo, now, busy):
        """True when the last start by the app was for this state. busy: a chat hides its corrected item from `now`, so from that start too."""
        tried = self.tried.get(repo.name)
        if not now or not tried:
            return False
        items = [i for i in tried[1] if " " not in i or not self.chat_works(repo, i.split()[0], busy)]
        return [tried[0], items] == now and self.last_limit.get(repo.name, 0) in (0, *tried[2:])

    @staticmethod
    def chat_works(repo, tid, busy):
        key = f"{repo.name}:{tid}"
        return any(c == key or c.startswith(f"{key}:") for c in busy)

    @staticmethod
    def stopped_at_limit(card):
        """When the item of a card can start again after a usage limit, or 0 when no limit stopped it."""
        return usage_stop.again(card["detail"]) if card["state"] == "failed" else 0

    def limit(self, repo, look):
        return max((self.stopped_at_limit(c) for c in look["cards"]), default=0)

    @staticmethod
    def with_pr(repo):
        return {f"T-{m[1]}" for p in repo.prs if (m := ITEM_BRANCH.match(p["headRefName"])) and m[1]}

    def items(self, repo, look, busy=()):
        """The items that a run can build now without the owner. busy: the ids of the chats that work now."""
        return list(self.found(repo, look, busy))

    def found(self, repo, look, busy):
        """Those items, each with the hash of its corrected plan, or ""."""
        chunks = parse_plan(repo.plan())
        here = repo.github.split("/")[-1]
        other = {i["id"]: name for c in chunks for i in c["items"] if i["repo"] and (name := i["repo"].split("/")[-1]) != here}
        cards = {c["item"]: c for c in look["cards"]}
        off = {c["id"] for c in look.get("checked", [])} | {f"{repo.name}:{r['item']}" for r in look["rows"] if r["group"] == "done"}
        builds = Builds(repo.folder, None)
        builds.name = here
        plans = {t: builds.corrected(t, other.get(t)) for t in {*cards, *(i["id"] for c in chunks for i in c["items"])}}

        def free(tid):
            card = cards.get(tid)
            key = f"{repo.name}:{tid}"
            if plans.get(tid) and self.chat_works(repo, tid, busy):
                return False  # a chat of the item can still change the plan
            if card and not plans.get(tid) and not self.stopped_at_limit(card) and not (card["questions"] and (Path(card["questions"]["folder"]) / "IMPLEMENTME.md").exists() and f"{card['id']}:questions" not in busy):
                return False  # it waits for the owner. A card with questions is free when its plan has the answers (needs_owner reads them)
            return f"{repo.name}:{tid}" not in off and not builds.needs_owner(tid, other.get(tid), bool(card and self.stopped_at_limit(card)))

        found = find_wave(chunks)[0]
        found += [t for t, c in cards.items() if t not in found and (self.stopped_at_limit(c) or plans[t])]  # it was built on an open PR (on_pr.py)
        return {t: plans.get(t, "") for t in found if t not in self.with_pr(repo) and free(t)}

    def state(self, repo, look, busy=()):
        """[the commit of main, the items], or None when there is nothing to build."""
        main = git(repo.folder, "rev-parse", "-q", "--verify", "origin/main")
        items = [f"{t} {plan}".rstrip() for t, plan in self.found(repo, look, busy).items()] if main and repo.github and repo.prs is not None else []
        return [main, items] if items else None

    def due(self, repo, look, busy=()):
        """The items to start now, or an empty list."""
        now = None if look["running"] or look["hold"] else self.state(repo, look, busy)
        if self.repeats(repo, now, busy):  # a chat started to work after the look that gave `hold`
            now = None
        if not now or self.seen.get(repo.name, (None,))[0] != now:
            self.seen[repo.name] = (now, time.monotonic())
            return []
        return [i.split()[0] for i in now[1]] if time.monotonic() - self.seen[repo.name][1] >= CALM else []

    def started(self, repo):
        """Remember this start, also after a restart of the app."""
        self.tried[repo.name] = [*self.seen.pop(repo.name)[0], self.last_limit.get(repo.name, 0)]
        write_json(self.file, self.tried)
