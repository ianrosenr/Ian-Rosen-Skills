"""The planning sessions of shipit home: the next grill, architecture or ready session of each repo, in its own chat. The rules are the ones of ahead.py.
The owner starts grill and architecture. Ready starts by itself, one time for each step, but not after Stop.

A step is (chunk, next session). The chat of a step has it in `step` until plan.md moves to another step, and then it is a normal chat.
"""
from __future__ import annotations

import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import IO

import ahead
import holds
from chats import LEAD, Chats
from contracts import MODES
from plan_md import parse_plan
from repos import Repo, git, has_plan
from run_record import read_json, write_json
from session_row import Next, SessionRow, Step
from session_rules import first_message


class Sessions:
    """tell: sends an event to the window. wake: makes the app look again now. file: keeps what ready started, also after the app starts again. A file next to it keeps what the merges of plan PRs found."""

    def __init__(self, chats: Chats, tell: Callable[[dict[str, str]], None], wake: Callable[[], None], file: Path) -> None:
        self.chats, self.tell, self.wake, self.file = chats, tell, wake, file
        # repo -> the chunk whose ready session had its start
        self.ready: dict[str, int] = {repo: n for repo, n in (read_json(file) or {}).items() if isinstance(n, int)}
        self.lock = threading.RLock()
        self.tried: dict[str, str] = {}  # repo -> the branch head of the last merge
        self.on_hold: dict[str, int] = {}  # repo -> the plan PR that the last merge found on hold
        self.running: set[str] = set()  # the repos that update main now
        self.stuck: dict[str, str] = {}  # repo -> the problem with its main that the owner got
        self.locks: dict[str, IO[str]] = {}  # repo -> the open lock file of ahead.py, while the app has a session or a merge there
        self.found = file.with_name("plan-follow.json")  # "<kind>:<repo>" -> tried, on_hold and stuck, so a restart tries and tells nothing two times
        for key, value in (read_json(self.found) or {}).items():
            kind, _, name = key.partition(":")
            if kind == "tried" and isinstance(value, str):
                self.tried[name] = value
            elif kind == "on_hold" and isinstance(value, int):
                self.on_hold[name] = value
            elif kind == "stuck" and isinstance(value, str):
                self.stuck[name] = value

    def busy(self) -> set[str]:
        """The chats that work or ask something, or have a message that waits for the restart of the app."""
        return {c["id"] for c in self.chats.list() if c["busy"] or c["asks"] or c["question"] or c["queued"]}

    def of(self, repo: Repo) -> list[tuple[str, Step]]:
        """(chat, step) of each session chat of the repo."""
        return [(c["id"], step) for c in list(self.chats.all.values()) if c["repo"] == repo.name and (step := c.get("step"))]

    def hold(self, repo: Repo) -> bool:
        """Take the lock of ahead.py, so no terminal window starts a session of the repo. False: a window has it."""
        with self.lock:
            if repo.name not in self.locks and (held := ahead.lock(repo.folder)):
                self.locks[repo.name] = held
            return repo.name in self.locks

    def keep_lock(self, repo: Repo) -> None:
        """The app has the lock while a session chat of the repo is not finished, or while it merges there."""
        with self.lock:
            if self.of(repo) or repo.name in self.running:
                self.hold(repo)
            elif held := self.locks.pop(repo.name, None):
                held.close()

    def plan(self, repo: Repo) -> tuple[Step | None, int | None, bool]:
        """(the next draft chunk of the main folder or None, the draft chunk with a plan branch or None, True when origin/main has the next one as not draft)."""
        drafts = ahead.draft_chunks((repo.folder / "plan.md").read_text())
        if not drafts:
            return None, None, False
        branches = ahead.plan_branches(repo.folder)
        waits = next((c["n"] for c in drafts if f"plan-chunk-{c['n']}" in branches), None)
        stale = any(c["n"] == drafts[0]["n"] and c["status"] != "draft" for c in parse_plan(git(repo.folder, "show", "origin/main:plan.md")))
        return drafts[0], waits, stale

    def show(self, repo: Repo) -> SessionRow | None:
        """The row of the repo, or None."""
        if not has_plan(repo.folder):
            return None
        with self.lock:
            busy, (first, waits, stale) = self.busy(), self.plan(repo)
            chats = self.of(repo)
            # A step stays while its chat works. It also stays while the folder is not on main: that plan.md is of another branch
            active = next((c for c in chats if c[0] in busy), None) or (chats[0] if chats and not ahead.on_main(repo.folder) else None)
            step: Step | None = {"n": first["n"], "name": first["name"], "next": first["next"]} if first else None
            n = self.ready.get(repo.name)
            # The plan of main moved to another step -> the same ready step can start by itself when it comes back
            if n is not None and not active and waits is None and not stale and (not step or (step["n"], step["next"]) != (n, "ready")) and ahead.on_main(repo.folder):
                self.started(repo, None)
            for chat, old in [] if active else chats:
                if not step or (old["n"], old["next"]) != (step["n"], step["next"]):
                    self.chats.update(chat, step=None)
            self.keep_lock(repo)
            if active:
                return row(repo, active[1], active[0])
            if not step or waits is not None or stale:
                return None
            return row(repo, step, next((chat for chat, _ in self.of(repo)), ""))

    def start(self, repo: Repo, n: int, then: Next) -> str:
        """Start the session of the row in a new chat, or give the chat that it has. Return the chat."""
        with self.lock:
            found = self.show(repo)
            if not found or (found["n"], found["next"]) != (n, then):
                raise ValueError("This session does not wait any more")
            if found["chat"]:
                return found["chat"]
            if repo.name in self.running:  # the merge of a plan PR removes its branch before main has the new plan
                raise ValueError(f"shipit gets the newest main of {repo.name}. Press again in a moment.")
            if not ahead.on_main(repo.folder):  # each skill starts with `git checkout main`
                raise ValueError(f"The folder of {repo.name} is not on the branch main. The app does not take you off your branch. Switch to main, then press again.")
            if not self.hold(repo):
                raise ValueError(f"A terminal window with the sessions of {repo.name} is open. Continue there.")
            mode = next(m for m, c in MODES.items() if c["role"] == then and c["rules"] == "skill")
            chat = f"{repo.name}:session-{int(time.time() * 1000)}"
            self.chats.add(chat, found["title"], repo.folder, mode, repo=repo.name)
            self.chats.update(chat, step={"n": found["n"], "name": found["name"], "next": found["next"]})
            try:
                self.chats.send(chat, first_message(self.chats.all[chat]["provider"], then, f"chunk {n}"))
            except ValueError:
                self.chats.remove(chat)  # the row gets its check mark again
                self.keep_lock(repo)
                raise
            if then == "ready":
                self.started(repo, n)
            return chat

    def started(self, repo: Repo, n: int | None) -> None:
        """Keep the chunk whose ready session had its start. None: forget it."""
        if n is None:
            self.ready.pop(repo.name, None)
        else:
            self.ready[repo.name] = n
        write_json(self.file, self.ready)

    def start_ready(self, repo: Repo) -> str | None:
        """Start the ready session of the row with no click. Return the new chat, or None. Grill and architecture wait for the owner."""
        with self.lock:
            # A merge of a plan PR, or main is old after a problem (its plan.md can show a merged chunk as a draft), or the Stop of the owner
            if repo.name in self.running or repo.name in self.stuck or (repo.common / "shipit" / "wave-stop").exists():
                return None
            found = self.show(repo)
            if not found or found["next"] != "ready" or found["chat"] or self.ready.get(repo.name) == found["n"]:
                return None
            if not ahead.on_main(repo.folder) or not self.hold(repo):  # it starts when the folder and the terminal are free
                return None
            try:
                return self.start(repo, found["n"], "ready")
            except ValueError as e:
                self.started(repo, found["n"])  # no new try at each look
                self.chats.entry(LEAD, "note", f"Cannot start the ready check of chunk {found['n']} of {repo.name}: {e}. Press its check mark under Ready checks.")
                return None

    def follow(self, repo: Repo, fresh: bool) -> None:
        """While a plan branch waits, or after a problem with main: update main, and merge the plan PR one time for each head of the branch. It works in a thread, because the merge waits for checks.
        fresh: GitHub was asked just now, so main can have a merge of the owner.
        It does nothing while the main folder is on another branch, or while a terminal window has the sessions."""
        if not has_plan(repo.folder) or repo.name in self.running or any(chat in self.busy() for chat, _ in self.of(repo)):
            return
        first, waits, stale = self.plan(repo)
        if waits is None and not stale and repo.name not in self.stuck or not ahead.on_main(repo.folder):
            return
        head = git(repo.folder, "rev-parse", f"plan-chunk-{waits}") if waits is not None else ""
        number = self.on_hold.get(repo.name)
        if head and number and not holds.find(repo.common, number=number, branch=f"plan-chunk-{waits}"):  # the hold ended
            del self.on_hold[repo.name]
            self.tried.pop(repo.name, None)
        merge = bool(head) and self.tried.get(repo.name) != head
        if (not merge or repo.name in self.stuck) and not fresh:  # a problem with main: try again only at a refresh
            return
        with self.lock:
            if not self.hold(repo):
                return
            self.running.add(repo.name)
        if merge:
            self.tried[repo.name] = head
        threading.Thread(target=self.update, args=(repo, waits if waits is not None else first["n"] if first else None, merge, head), daemon=True).start()

    def update(self, repo: Repo, n: int | None, merge: bool, head: str) -> None:
        try:
            done = ahead.merge_plan(repo.folder / "plan.md", n, merge, head=head)
            if done is None:  # the owner changed the branch just now
                self.tried.pop(repo.name, None)
                return
            problem, merged, why = done
            if merged:
                self.tell({"type": "said", "text": f"shipit merged the plan PR of chunk {n} in {repo.name} ({merged})."})
            if problem:
                if not merged:
                    self.tried.pop(repo.name, None)  # no merge was tried
                if self.stuck.get(repo.name) != problem:
                    self.chats.entry(LEAD, "note", f"Cannot get the newest main of {repo.name}: {problem}")
                self.stuck[repo.name] = problem
                return
            self.stuck.pop(repo.name, None)
            if ": on hold: " in why:
                self.on_hold[repo.name] = int(why[1:why.index(":")])  # why starts with `#<number>:`
                self.chats.entry(LEAD, "note", f"shipit does not merge the plan PR of chunk {n} of {repo.name}: {why}. Do not merge it. shipit tries again after the hold ends.")
            elif why:  # one time for each head: only a merge gives it
                self.chats.entry(LEAD, "note", f"Merge the plan PR of chunk {n} of {repo.name} on GitHub. shipit did not merge it: {why}. "
                                              f"You closed that PR, and you do not want its answers -> run `git branch -D plan-chunk-{n}` in {repo.folder}.")
        finally:
            try:
                self.keep_found()
            finally:  # also when the write fails: a repo that stays in `running` stops the restart and the queue
                self.running.discard(repo.name)
                self.keep_lock(repo)
                self.wake()

    def keep_found(self) -> None:
        with self.lock:
            found: dict[str, object] = {f"tried:{name}": head for name, head in list(self.tried.items())}
            found.update({f"on_hold:{name}": number for name, number in list(self.on_hold.items())})
            found.update({f"stuck:{name}": problem for name, problem in list(self.stuck.items())})
            write_json(self.found, found)


def row(repo: Repo, step: Step, chat: str) -> SessionRow:
    return {"repo": repo.name, "n": step["n"], "name": step["name"], "next": step["next"], "title": f"{ahead.JOBS[step['next']]}: {step['name']}", "chat": chat}


def waits_line(session: SessionRow) -> str:
    """The line of the row in the state that the lead agent gets."""
    where = f"in the chat {session['chat']}" if session["chat"] else "It has no chat yet" if session["next"] == "ready" else "Only the owner starts it"
    return f"  waits for the owner: a planning session in {session['repo']}: /irs:{session['next']} chunk {session['n']} ({session['name']}). {where}"
