"""The builds of the work chats: it starts skills/shipit/work.py for a chat, keeps its line up to date, and tells the chat how it ended. work.py does the work.

A build has its own process, so it goes on when the app stops. The record of the chat (chats.json) says which build it has, so the app finds it again.
"""

import json
import subprocess
import sys
import threading
import time
from contextlib import suppress
from pathlib import Path

import build_line
import check_news
import build_news
import build_wait
import usage_stop
import work_md
from board import stage
from check_news import inside
from contracts import ROOT
from programs import clean_env
from run_lock import stop_run
from repos import PULL
from run_record import PAUSED, PR, read_json
from work import place
from work_pr import MODE

SCRIPT = ROOT / "skills" / "shipit" / "work.py"
STARTS = 3  # a build that dies with no result starts again. Not more often: something is wrong then
ENDS = {PR: "The build is ready", PAUSED: "The build stopped, and its finished steps stay. Write here to go on",
        "andon": "An agent has a question for you", "not clean": "The work is not done: the review is not clean", "failing": "The work is not done: an agent could not finish it",
        "failed": "The work is not done: a step failed", "stopped": "The build did not start"}


def words(line):
    """A line of work.py for the owner, for example `impl-2: started` -> `Fixing: started`. The stages are the ones of the table of shipit."""
    label, mark, said = line.partition(": ")
    name = stage("runs", label)[1] if label.partition("-")[0] in ("impl", "review", "security") and mark else label
    return f"{name[:1].upper()}{name[1:]}{mark}{said}"


def limit_wait(result):
    """When a build with this result goes on by itself, after a usage limit. 0: it does not wait."""
    return usage_stop.again(result.get("reason", "")) if result.get("state") == "failed" else 0


class Builds:
    def __init__(self, chats, ended=lambda: None, kept=SCRIPT.parent):
        """kept: the folder with the copies of the versions."""
        self.kept = Path(kept)
        self.chats, self.ended, self.mine, self.lock = chats, ended, {}, threading.RLock()  # mine: chat -> the process, when this app started it
        self.stopping = 0  # the stops that did not end yet

    def of(self, chat):
        return self.chats.all.get(chat, {}).get("build")

    def start(self, chat, text=None):
        """text: the instructions. None: go on with the build that stopped."""
        with self.lock:
            c = self.chats.all.get(chat)
            if not c or c["mode"] != MODE:
                raise ValueError(f"No work chat {chat}. The input of the chat has its id")
            if c.get("build"):
                raise ValueError("A build of this chat runs. The app sends a message when it ends")
            if text is not None and (wrong := work_md.problem(text)):
                raise ValueError(f"The instructions do not have the right form: {wrong}")
            folder = place(Path(c["cwd"]))
            folder.mkdir(parents=True, exist_ok=True)
            if text is not None:
                (folder / "instructions.md").write_text(text.strip() + "\n")
            (folder / "steps.log").unlink(missing_ok=True)
            if text is not None:  # a new build. `continue` is the same build, and its messages stay told
                self.chats.update(chat, told=[])
            now = time.time()
            self.run(chat, {"place": str(folder), "shown": 0, "starts": 0, "step": build_line.STARTS, "line": f"{build_line.STARTS}, 0 min", "began": now, "moved": now}, go_on=text is None)
        self.chats.tell_about(chat)

    def run(self, chat, build, go_on):
        env = {k: v for k, v in clean_env().items() if k not in ("IRS_ROLE", "TERM_PROGRAM")}
        saved = build.get("script", "")
        # chats.json is in a folder that the lead agent can write: run only a copy that the app keeps. Check and run the same resolved path, so a link cannot change between the two
        script = str(Path(saved).resolve())
        if not (saved and Path(script).is_file() and Path(script).is_relative_to(self.kept.resolve())):
            script = str(SCRIPT)  # a new build. It keeps the files of this version until its end
        with (Path(build["place"]) / "output.log").open("a") as out:
            p = subprocess.Popen([sys.executable, script, *(["--continue"] if go_on else [])], cwd=self.chats.all[chat]["cwd"], env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        self.mine[chat] = p
        self.chats.update(chat, build={**build, "script": script, "pid": p.pid, "starts": build["starts"] + 1})

    def runs(self, chat, build):
        p = self.mine.get(chat)
        if p and p.pid == build["pid"]:
            return p.poll() is None
        # an earlier start of the app started it. -ww: else COLUMNS can cut the command before "work.py"
        return "work.py" in subprocess.run(["ps", "-o", "command=", "-p", str(build["pid"]), "-ww"], capture_output=True, text=True).stdout

    def stop(self, chat, hold=False):
        """Stop the build and the agents that it started. It returns at once, and look() tells the chat.
        hold: the result does not start the agent, also when the build ended by itself. It goes with the next message."""
        with self.lock:
            if not (build := self.of(chat)):
                return
            self.chats.update(chat, build={**build, "stopped": True, "hold": hold or build.get("hold", False), "step": "The build stops", "line": "The build stops"})
        self.chats.tell_about(chat)

        def end():
            stop_run(Path(build["place"]) / "build.lock")
            while self.runs(chat, build):  # it did not have its lock yet
                time.sleep(0.2)
                stop_run(Path(build["place"]) / "build.lock")
            with self.lock:
                self.stopping -= 1
        with self.lock:
            self.stopping += 1
        threading.Thread(target=end).start()  # no daemon: the app waits for it

    # ------------------------------------------------------------ what the chat sees

    def look(self):
        """Keep the line of each build up to date, and take the end of a build. The app calls it every few seconds."""
        table = build_wait.processes() if any(c.get("build") for c in list(self.chats.all.values())) else {}
        for chat in list(self.chats.all):
            self.look_chat(chat, table)

    def look_chat(self, chat, table=None):
        """look() for one chat. table: build_wait.processes(), else it reads it."""
        with self.lock:
            if build := self.of(chat):
                self.look_at(chat, build, build_wait.processes() if table is None else table)

    def look_at(self, chat, build, table):
        folder, alive, now = Path(build["place"]), self.runs(chat, build), time.time()  # runs() first: a build writes its result before it ends
        lines, at = [], now
        with suppress(OSError):
            at = (folder / "steps.log").stat().st_mtime
            lines = (folder / "steps.log").read_text().splitlines()
        if not build.get("stopped") and not build.get("waits"):  # a stopped build gets no new message, and the line of a build that waits for a usage limit stays
            if len(lines) > build["shown"]:
                build = {**build, "shown": len(lines), "step": words(lines[-1]), "moved": at, "quiet": False}
            others = [c["build"]["pid"] for x, c in list(self.chats.all.items()) if x != chat and c.get("build")]
            build = build_line.update({"moved": now, **build}, lines, at, words, build_wait.of(table, build["pid"], others), now)
            build_news.steps(self.chats, chat, lines)
            if alive:
                build = build_news.quiet(self.chats, chat, build, Path(self.chats.all[chat]["cwd"]), now)
        if build != (old := self.of(chat)):
            self.chats.update(chat, build=build)
            if build.get("line") != old.get("line"):
                self.chats.tell_about(chat)
        if alive:
            return
        result = read_json(folder / "result.json") or {}
        if result.get("pid") != build["pid"]:  # it died with no result. That file is of an earlier run
            if not build.get("stopped") and build["starts"] < STARTS and Path(self.chats.all[chat]["cwd"]).is_dir():
                self.chats.entry(chat, "event", "The build ended before its last step. It goes on now.")
                stop_run(folder / "build.lock")
                return self.run(chat, build, go_on=True)
            result = {"state": PAUSED if build.get("stopped") else "failed", "reason": f"The build gave no result. Its output is in {folder / 'output.log'}"}
        if again := limit_wait(result):
            if build.get("stopped"):
                result["state"] = PAUSED
            elif time.time() >= again:
                return self.run(chat, {**build, "starts": 0, "waits": 0, "began": time.time(), "moved": time.time(), "quiet": False}, go_on=True)
            else:
                if not build.get("waits"):
                    step = f"Your usage limit is reached. The build goes on by itself after {usage_stop.clock(again)}"
                    self.chats.entry(chat, "event", f"{step}.")
                    self.chats.update(chat, build={**build, "waits": again, "step": step, "line": step})
                    self.chats.tell_about(chat)
                return
        self.tell(chat, result, build.get("hold", False))

    def tell(self, chat, result, hold=False):
        """Give the result to the agent of the chat. After Stop, or with hold, it waits for the next message."""
        said, facts = f"[shipit] {ENDS.get(result['state'], result['state'])}.", f"<build>\n{inside(json.dumps(result, indent=1))}\n</build>"
        self.mine.pop(chat, None)
        waits = hold or result["state"] == PAUSED
        self.chats.update(chat, build=None, facts=facts if waits else "")
        if result["state"] == PR and (url := PULL.search(result.get("url") or "")):
            check_news.watch(self.chats, chat, int(url[0].rsplit("/", 1)[1]))
        if waits:
            self.chats.entry(chat, "event", said)
        else:
            try:
                self.chats.send(chat, said, "event", facts)
            except ValueError as e:  # for example, the program is not there
                self.chats.hold_back(chat, facts)
                self.chats.entry(chat, "note", f"{said.removeprefix('[shipit] ')} The agent of this chat did not get it: {e}")
        self.chats.tell_about(chat)
        self.ended()

    def context(self, chat):
        """What the agent of the chat must know with its next message, and the mark of it for given()."""
        c = self.chats.all.get(chat, {})
        build, unsent = c.get("build"), c.get("unsent", [])
        facts = f"<build>\nA build runs now. {inside(build['step'])}\n</build>" if build else c.get("facts", "")
        unsent = [u for u in unsent if "entry" not in u]  # a message of a separate chat: lead_mail.py gives it
        return "\n\n".join(x for x in (facts, *(u["text"] for u in unsent)) if x), (facts, [u["id"] for u in unsent])

    def given(self, chat, mark):
        """The agent got the context, so the next message does not give it again. What came after context() stays."""
        facts, ids = mark
        with self.chats.lock:
            c = self.chats.all[chat]
            if facts and c.get("facts") == facts:
                self.chats.update(chat, facts="")
            if ids:
                self.chats.update(chat, unsent=[u for u in c.get("unsent", []) if u["id"] not in ids])
