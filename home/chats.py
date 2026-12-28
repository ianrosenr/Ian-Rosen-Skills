"""The chats: the lead chat that is always there, and the separate ones. It keeps each message, so a chat continues after a restart."""

import json
import re
import threading
import time
import uuid
from pathlib import Path

import pictures
from claude_client import ClaudeClient, Refused
from codex_client import CodexClient
from contracts import MODES, claude_args, rules_text, session_env

LEAD = "lead"
PROOF_SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "shipit" / "pr_proof.py"
IDLE_MINUTES = 20  # then the program of a chat closes. The next message opens the same conversation again
SHOWN = 400  # the newest messages that the window gets


class Chats:
    """changed: called with an event for the window: {"type": "entry"|"delta"|"chat"|"gone", "chat": id, ...}.
    models: a Models. args, env: what each Claude session gets, on top of its contract. lead_env: what only the lead chat gets, on top of env."""

    def __init__(self, folder, changed, models, args=(), env=None, lead_env=None):
        self.folder, self.changed, self.lock, self.args, self.env = Path(folder), changed, threading.RLock(), list(args), env or {}
        self.lead_env = lead_env or {}
        self.models, self.changing = models, threading.Lock()  # changing: one change of a model at a time
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.file = self.folder / "chats.json"
        try:
            self.all = json.loads(self.file.read_text())
        except (OSError, ValueError):
            self.all = {}
        self.live = {}  # chat -> {client, busy, asks, used, model, late, deaf}. model: the one that the program reports. late: the turn started before a change of the model. deaf: it did not answer a change

    # ------------------------------------------------------------ the list

    def add(self, chat, title, cwd, mode="home-chat", given="", provider="claude", repo="", item="", added=()):
        """Make a chat, or return the one that is there. given: the input that goes below the rules."""
        with self.lock:
            if chat not in self.all:
                self.all[chat] = {"id": chat, "title": title, "cwd": str(cwd), "mode": mode, "given": given, "provider": provider, "repo": repo, "item": item,
                                  "added": list(added), "session": str(uuid.uuid4()) if provider == "claude" else "", "started": False, "at": time.time()}
                self.save()
        self.changed({"type": "chat", "chat": chat, "about": self.about(chat)})
        return chat

    def update(self, chat, **facts):
        with self.lock:
            self.all[chat].update(facts)
            self.save()

    def save(self):
        part = self.file.with_suffix(".part")
        part.write_text(json.dumps(self.all, indent=1))
        part.replace(self.file)

    def about(self, chat):
        c, live = self.all[chat], self.live.get(chat, {})
        build = c.get("build")  # builds.py: the agents that build the work of this chat
        return {**{k: c[k] for k in ("id", "title", "provider", "repo", "item", "at")}, "busy": live.get("busy", False) or bool(build), "builds": (build or {}).get("step", ""), "asks": list(live.get("asks", {}).values()),
                "model": c.get("model", ""), "default": self.default(chat), "uses": live.get("model", ""), "late": live.get("late", False)}

    def tell_about(self, chat):
        if chat in self.all:
            self.changed({"type": "chat", "chat": chat, "about": self.about(chat)})

    def default(self, chat):
        """The model of a chat when the owner chose none."""
        c = self.all[chat]
        return self.models.about("codex")["default"] if c["provider"] == "codex" else MODES.get(c["mode"], {}).get("model", "")

    def list(self):
        with self.lock:
            return [self.about(c) for c in self.all]

    def remove(self, chat, wipe=False):
        """Take a chat off the list, and delete its images. Its messages stay in the folder. wipe: a new chat with this id does not show them."""
        if chat == LEAD:
            raise ValueError("The lead chat stays")
        with self.lock:
            live = self.live.pop(chat, None)
            self.all.pop(chat, None)
            self.save()
            pictures.delete(self.images(chat))
            if wipe:
                self.put_away(chat)
        if live:
            live["client"].close()
        self.changed({"type": "gone", "chat": chat})

    def put_away(self, chat):
        """Keep the messages in a file that the window does not show."""
        if self.path(chat).exists():
            self.path(chat).rename(self.folder / f"{self.path(chat).stem}-{time.time_ns()}.jsonl")

    def clear(self, chat):
        """Start the conversation of a Claude chat from zero."""
        with self.lock:
            live = self.live.pop(chat, None)
            self.put_away(chat)
            pictures.delete(self.images(chat))
            self.update(chat, session=str(uuid.uuid4()), started=False)
            self.changed({"type": "clear", "chat": chat, "about": self.about(chat)})  # in the lock: before the first new message
        if live:
            live["client"].close()

    # ------------------------------------------------------------ the messages

    def path(self, chat):
        return self.folder / f"{re.sub(r'[^A-Za-z0-9._-]', '_', chat)}.jsonl"

    def images(self, chat):
        """The folder with the images of a chat."""
        return self.folder / "images" / self.path(chat).stem

    def image(self, chat, name):
        if chat not in self.all:
            raise ValueError("This chat is not there any more")
        return pictures.load(self.images(chat), name)

    def entries(self, chat, limit=SHOWN):
        try:
            lines = self.path(chat).read_text().splitlines()[-limit:]
        except OSError:
            return []
        return [json.loads(x) for x in lines if x.strip()]

    def entry(self, chat, role, text, images=()):
        """role: owner, lead (the lead agent wrote it for the owner), agent, tool, event (from shipit), note (from the app) or sign_in. images: the names of the files."""
        data = {"id": str(uuid.uuid4()), "role": role, "text": text, "at": time.time(), **({"images": list(images)} if images else {})}
        with self.lock:
            with self.path(chat).open("a") as f:
                f.write(json.dumps(data) + "\n")
        self.changed({"type": "entry", "chat": chat, "entry": data})

    # ------------------------------------------------------------ the conversation

    def send(self, chat, text, role="owner", context="", images=()):
        """context: facts for the agent that the owner does not see in the chat. images: what pictures.read() gives.
        Return what the chat did before: "asks", "works" or "rests"."""
        with self.lock:
            if chat not in self.all:
                raise ValueError("This chat is not there any more")
            live = self.live.get(chat)
            if live and live["deaf"] and not live["busy"]:  # the same conversation, in a program that starts with the choice of the owner
                self.live.pop(chat)
                live["client"].close()
                live = None
            live = live or self.open(chat)
            live["used"] = time.time()
            before = "asks" if live["asks"] else "works" if live["busy"] else "rests"
            files = pictures.save(self.images(chat), images) if images else []
        self.entry(chat, role, text, [f.name for f in files])
        self.busy(chat, True)
        try:
            live["client"].send("\n\n".join(x for x in (context, text) if x), files)
        except ValueError:
            self.busy(chat, False)
            raise
        return before

    def choose(self, chat, model):
        """The model of this chat from now on. "": the default. The conversation stays."""
        with self.changing:
            with self.lock:
                live, before = self.live.get(chat), self.all[chat].get("model", "")
                self.update(chat, model=model)
                if live:
                    used, live["late"] = live["model"], live["busy"]
                    if not live["busy"]:
                        live["model"] = ""  # no answer of the new one yet
            problem = None
            if live:
                try:
                    live["client"].choose(model or self.default(chat))  # not in the lock: the answer comes in event()
                except ValueError as e:
                    problem = e
            with self.lock:
                same = live and self.live.get(chat) is live  # else the program ended, or the owner cleared or ended the chat. The next program starts with the choice
                if same and isinstance(problem, Refused):
                    live["late"], live["model"] = False, live["model"] or used
                    self.update(chat, model=before)
                    self.entry(chat, "note", f"The model did not change: {problem}. Select another model.")
                elif same and problem:
                    live["deaf"] = True
                if chat in self.all:
                    self.changed({"type": "chat", "chat": chat, "about": self.about(chat)})

    def open(self, chat):
        c = self.all[chat]
        if not Path(c["cwd"]).is_dir():
            raise ValueError(f"The folder of this chat is gone: {c['cwd']}")
        rules = f"{rules_text(c['mode'], c['added'])}\n# Input\n{c['given']}\n"
        if c["mode"] == "home-work":  # not in `given`: a chat that was made before the rules named the script needs it too
            rules += f"The proof script: {PROOF_SCRIPT}\n"
        live = {"client": None, "busy": False, "asks": {}, "used": time.time(), "model": "", "late": False, "deaf": False}
        on_event = lambda kind, data: self.event(chat, live, kind, data)  # noqa: E731
        if c["provider"] == "codex":
            live["client"] = CodexClient(c["cwd"], rules, c["session"] or None, on_event, lambda thread: self.update(chat, session=thread), c.get("model") or self.default(chat))
        else:
            file = self.folder / f"{self.path(chat).stem}-rules.md"
            file.write_text(rules)
            live["client"] = ClaudeClient(c["cwd"], [*claude_args(c["mode"], file, c.get("model")), *self.args], {**session_env(c["mode"]), **self.env, **(self.lead_env if chat == LEAD else {})}, c["session"], c["started"], on_event)
        self.live[chat] = live
        return live

    def busy(self, chat, value):
        with self.lock:
            live = self.live.get(chat)
            if not live or live["busy"] == value:
                return
            live["busy"], live["used"] = value, time.time()
            if not value and live["late"]:  # the turn had no step after the change, so the new model did not answer yet
                live["model"], live["late"] = "", False
        self.changed({"type": "chat", "chat": chat, "about": self.about(chat)})

    def event(self, chat, live, kind, data):
        with self.lock:  # a chat that is cleared now must not get the last words of its old program
            self.take(chat, live, kind, data)

    def take(self, chat, live, kind, data):
        if self.live.get(chat) is not live:  # an old program of this chat, or a chat that is gone
            return
        if kind == "delta":
            self.changed({"type": "delta", "chat": chat, "text": data})
        elif kind in ("text", "tool"):
            if not self.all[chat]["started"]:
                self.update(chat, started=True)  # now the program has a record that it can open again
            self.entry(chat, "agent" if kind == "text" else "tool", data)
        elif kind == "model":
            c = self.all[chat]
            late = live["late"] and data != self.models.real(c["provider"], c.get("model") or self.default(chat))
            if (data, late) != (live["model"], live["late"]):
                live["model"], live["late"] = data, late
                self.changed({"type": "chat", "chat": chat, "about": self.about(chat)})
        elif kind == "busy":
            self.busy(chat, data)
        elif kind == "error":
            self.entry(chat, "note", data)
        elif kind == "sign_in":
            self.entry(chat, "sign_in", self.all[chat]["provider"])
        elif kind in ("ask", "ask_gone"):
            with self.lock:
                if kind == "ask":
                    live["asks"][data["id"]] = data
                else:
                    live["asks"].pop(data, None)
            self.changed({"type": "chat", "chat": chat, "about": self.about(chat)})
        elif kind == "closed":
            with self.lock:
                self.live.pop(chat, None)
            self.changed({"type": "chat", "chat": chat, "about": self.about(chat)})

    def answer(self, chat, ask, reply):
        live = self.live.get(chat)
        if not live or ask not in live["asks"]:
            raise ValueError("This question is not open any more")
        live["client"].answer(ask, reply)
        asked = live["asks"].pop(ask)
        if "answers" in reply:
            names = {q["id"]: q["question"] for q in asked["questions"]}
            said = "\n".join(f"{names.get(q, q)} **{a}**" for q, a in reply["answers"].items())
        else:
            said = f"{'Allowed' if reply.get('allow') else 'Not allowed'}: `{asked['text'][:200]}`"
        self.entry(chat, "owner", said)
        self.changed({"type": "chat", "chat": chat, "about": self.about(chat)})

    def interrupt(self, chat):
        if live := self.live.get(chat):
            live["client"].interrupt()

    def rest(self):
        """Close the program of each chat that nobody used for some time."""
        with self.lock:
            old = [c for c, x in self.live.items() if not x["busy"] and not x["asks"] and time.time() - x["used"] > IDLE_MINUTES * 60]
            gone = [self.live.pop(c) for c in old]
        for live in gone:
            live["client"].close()

    def stop(self):
        with self.lock:
            gone, self.live = list(self.live.values()), {}
        for live in gone:
            live["client"].close()
