"""One conversation with the installed Codex, through `codex app-server`: one JSON object per line. It gives the same events as claude_client.py.

The start of the program and its first messages follow Infinitary (appServer.ts), MIT: LICENSE-infinitary.

The limits of a chat hold as for Claude (measured with Codex 0.166.0):
- Each shell command and each call of the edit tool goes through hooks/agent_guard.py first (provider_codex.HOOKED). So a chat that must not change a file cannot use the edit tool (IRS_NO_EDIT). The hook comes with the start options, so the settings of the owner stay as they are.
  provider_codex_hook.py approves only this hook. Another hook runs only after the owner approved it in Codex. Codex does not accept the hook -> the chat does not start.
- The folder of the chat counts as trusted for this program only, so Codex reads its AGENTS.md and writes nothing in the config file of the owner (provider_codex.trust).
- The commands get the environment of the chat. So `git push` fails in a chat that never pushes (contracts.session_env), and act.py has its key.
- Codex has no tool list as Claude has. Its sandbox lets a chat change only its folder and the temporary folders. For another folder, the automatic review of Codex decides (provider_codex.REVIEWER), as auto mode does in a Claude chat.
- The network is on, as in a Claude chat: act.py talks to the app, and `gh` to GitHub.
"""

import itertools
import json
import re
import subprocess
import threading
from contextlib import suppress

import provider_codex
from programs import clean_env, find

ENDS = {"completed": "ok", "failed": "failed", "declined": "refused"}  # the states of commands.py
WORKS = {"sandbox_workspace_write.network_access": True}  # the settings of a conversation that can use tools
ASKS = {"item/commandExecution/requestApproval": "Codex wants to run a command", "item/fileChange/requestApproval": "Codex wants to change files"}


class CodexClient:
    @staticmethod
    def new_session():
        """Codex gives the id of a new conversation at its start."""
        return ""

    def __init__(self, cwd, rules, thread, on_event, on_thread, choice="", tools=True, env=None):
        """choice: the model, or "" for the one of Codex. thread: the id of an earlier conversation, or None. on_thread: gets the id of a new one. tools: False -> it can change nothing, and has no MCP server, app, plugin or web search.
        env: the environment of the chat. The hook and each command get it."""
        path = find("codex")
        if not path:
            raise ValueError("Codex is not installed on this Mac")
        self.on_event, self.on_thread, self.thread, self.turn, self.choice = on_event, on_thread, None, None, choice
        self.reported, self.known = "", None  # reported: the model of the thread. known: the models that Codex listed
        self.sent = ""  # the model of the last turn/start
        self.ids, self.lock, self.asks, self.waiting, self.starting, self.closing = itertools.count(1), threading.Lock(), {}, {}, [], False
        self.order, self.listing = threading.RLock(), False  # order: one thread at a time sends from the queue `starting`
        self.background = {}  # {command or helper agent that did not end, also after the end of a turn: its thread}
        self.commands = {}  # {command that works now: its thread}
        self.p = subprocess.Popen([path, "app-server", *provider_codex.guard(path, clean_env(env)), *provider_codex.trust(cwd), "--listen", "stdio://"], cwd=cwd, env=clean_env(env), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        threading.Thread(target=self.read, daemon=True).start()
        self.request("initialize", {"clientInfo": {"name": "shipit_home", "title": "shipit home", "version": "1.0.0"}, "capabilities": None}, lambda r: None)
        self.write({"method": "initialized"})
        limits = {"cwd": str(cwd), "sandbox": "workspace-write" if tools else "read-only", "approvalPolicy": "on-request" if tools else "never", "approvalsReviewer": provider_codex.REVIEWER, "developerInstructions": rules, **({"config": WORKS} if tools else {}), **self.model()}
        start = lambda **more: self.request("thread/resume" if thread else "thread/start", {**limits, **({"threadId": thread} if thread else {}), **more}, self.opened)  # noqa: E731
        if tools:
            start()
        else:  # the sandbox does not stop these, so the config of this conversation turns them off
            self.request("config/read", {"cwd": str(cwd)}, lambda r: self.no_tools(r, start))

    def no_tools(self, result, start):
        names = result["config"].get("mcp_servers") or {}
        if bad := [n for n in names if not re.fullmatch(r"[A-Za-z0-9_-]+", n)]:
            self.on_event("error", f"Codex: the app cannot turn off the MCP server {bad[0]!r}. Its name can have only letters, digits, _ and -")
            return
        start(config={"web_search": "disabled", "features.apps": False, "features.plugins": False, "features.image_generation": False, **{f"mcp_servers.{n}.enabled": False for n in names}})

    def write(self, data):
        with self.lock:
            try:
                self.p.stdin.write(json.dumps(data) + "\n")
                self.p.stdin.flush()
            except (OSError, ValueError) as e:
                raise ValueError("The Codex session ended. Send the message again.") from e

    def request(self, method, params, done, refused=None, failed=None):
        """refused: runs when Codex answers with an error. None: the owner sees the error. failed: runs after the owner saw it."""
        n = next(self.ids)
        self.waiting[n] = done, refused, failed
        self.write({"id": n, "method": method, "params": params})

    def model(self):
        return {"model": self.choice} if self.choice else {}

    def choose(self, model):
        """Another model for this conversation. Codex uses it from its next turn on."""
        self.choice = model

    def opened(self, result):
        with self.lock:
            self.thread, self.reported = result["thread"]["id"], result.get("model", "")
        self.on_thread(self.thread)
        self.on_event("model", result.get("model", ""))
        self.drain()

    def listed(self, result):
        """The models that Codex knows."""
        self.known = result.get("data", [])
        self.listing = False
        self.drain()

    def not_listed(self):
        """The message that asked for the list does not go. The later messages do."""
        with self.order:
            self.starting.pop(0)
            self.listing = False
            self.drain()

    def send(self, text, images=()):
        """A message while Codex works goes into its turn. The turn ended in that moment -> the message starts a new turn. images: files."""
        with self.order:
            self.starting.append((text, images))
            self.drain()

    def drain(self):
        """Send in the order of the chat. Each message waits for the thread. A message with an image, and each one after it, waits for the list of models."""
        with self.order:
            while self.thread and self.starting:
                text, images = self.starting[0]
                if images and self.known is None:
                    if not self.listing:
                        self.listing = True
                        self.request("model/list", {"includeHidden": True}, self.listed, failed=self.not_listed)
                    return
                self.starting.pop(0)
                self.give(text, images)

    def give(self, text, images, new=False):
        """new: start a new turn, also when a turn seems to run."""
        turn = None if new else self.turn
        name = (turn and self.sent) or self.model().get("model") or self.reported  # a turn that runs keeps its model
        sees = all("image" in (m.get("inputModalities") or ["image"]) for m in self.known or [] if m.get("model") == name)  # a model with no inputModalities can see images (documentation of the app-server)
        if images and not sees:  # no image gets lost without a message
            self.on_event("error", f"The Codex model {name} cannot see images, so Codex did not get this message. Send it with no image, or select a model that can see images.")
            self.on_event("busy", bool(self.turn))
            return
        given = {"threadId": self.thread, "input": [*({"type": "localImage", "path": str(f)} for f in images), *([{"type": "text", "text": text, "text_elements": []}] if text else [])]}

        def start():
            self.sent = self.model().get("model") or self.reported
            self.request("turn/start", {**given, **self.model()}, lambda r: None)

        def missed():  # the turn ended before the message came. The new turn can have another model, so look at the images again
            self.give(text, images, new=True)

        if turn:
            self.request("turn/steer", {**given, "expectedTurnId": turn}, lambda r: None, missed)
        else:
            start()

    def interrupt(self):
        if self.thread and self.turn:
            self.request("turn/interrupt", {"threadId": self.thread, "turnId": self.turn}, lambda r: None)

    def answer(self, ask, reply):
        kind = self.asks.pop(ask, None)
        if kind is None:
            raise ValueError("This question is not open any more")
        if "answers" in reply:
            result = {"answers": {q: {"answers": [a]} for q, a in reply["answers"].items()}}
        else:
            result = {"decision": "accept" if reply.get("allow") else "decline"}
        self.write({"id": kind, "result": result})

    def close(self):
        self.closing = True
        with suppress(OSError):
            self.p.terminate()

    def read(self):
        for line in self.p.stdout:
            try:
                data = json.loads(line)
            except ValueError:
                continue
            if isinstance(data, dict):
                self.take(data)
        self.p.wait()
        if not self.closing:
            self.on_event("error", "The Codex session ended.")
        self.on_event("closed", "")

    def take(self, m):
        method, params = m.get("method"), m.get("params") or {}
        thread = params.get("threadId") or self.thread  # a helper agent has its own thread
        if not method:
            done, refused, failed = self.waiting.pop(m.get("id"), (None, None, None))
            if m.get("error") and refused:
                refused()
            elif m.get("error"):
                self.on_event("error", f"Codex: {m['error'].get('message', 'error')}")
                self.on_event("busy", bool(self.turn))
                if failed:
                    failed()
            elif done:
                done(m.get("result") or {})
        elif "id" in m:
            self.asked(m["id"], method, params)
        elif method == "turn/started" and thread != self.thread:
            self.background[thread] = thread
        elif method == "turn/completed" and thread != self.thread:  # the turn of the main agent goes on
            self.ended(thread)
            if params["turn"].get("status") == "interrupted":
                self.background = {k: v for k, v in self.background.items() if v != thread}
                self.stopped(thread)
        elif method == "turn/started":
            self.turn = params["turn"]["id"]
            self.on_event("busy", True)
            self.request("thread/read", {"threadId": self.thread}, lambda r: self.on_event("model", r["thread"].get("model", "")))  # the start of a turn does not name it
        elif method == "model/rerouted":
            self.on_event("model", params.get("toModel", ""))
        elif method == "turn/completed":
            self.turn = None
            if params["turn"].get("status") == "interrupted":  # Codex gives no end for a command that the owner stopped
                self.background = {k: v for k, v in self.background.items() if v != thread}  # a helper agent goes on
                self.stopped(thread)
            if error := params["turn"].get("error"):
                signed_out = error.get("codexErrorInfo") == "unauthorized"
                self.on_event("sign_in" if signed_out else "error", "" if signed_out else str(error.get("message") or "The turn ended with an error."))
            self.on_event("busy", False)
        elif method == "item/agentMessage/delta":
            self.on_event("delta", params.get("delta", ""))
        elif method == "item/completed" and params["item"]["type"] == "agentMessage" and params["item"].get("text", "").strip():
            self.on_event("text", params["item"]["text"])
        elif method == "thread/tokenUsage/updated":
            if thread == self.thread and (size := params["tokenUsage"]["last"]["inputTokens"]):
                self.on_event("size", size)
        elif method == "item/completed" and params["item"]["type"] == "commandExecution":
            item = params["item"]
            self.ended(item["id"])
            self.commands.pop(item["id"], None)
            self.on_event("command_end", {"key": item["id"], "state": ENDS.get(item.get("status"), "stopped"), "output": item.get("aggregatedOutput"), "code": item.get("exitCode")})
        elif method == "item/started" and params["item"]["type"] == "commandExecution":
            self.background[params["item"]["id"]] = self.commands[params["item"]["id"]] = thread
            self.on_event("tool", f"Command: {' '.join(params['item'].get('command', '').split())[:160]}")
            self.on_event("command", {"key": params["item"]["id"], "command": params["item"].get("command", "")})
        elif method == "item/started" and params["item"]["type"] in ("mcpToolCall", "dynamicToolCall", "webSearch", "collabAgentToolCall", "subAgentActivity"):
            self.on_event("tool", f"Tool: {params['item'].get('tool') or ('helper agent' if params['item']['type'] == 'subAgentActivity' else 'web search')}")
        elif method == "item/started" and params["item"]["type"] == "fileChange":
            self.on_event("tool", "Edit files")
        elif method == "serverRequest/resolved":
            ask = f"codex-{params.get('requestId')}"
            self.asks.pop(ask, None)
            self.on_event("ask_gone", ask)

    def ended(self, key):
        """A command or a helper agent ended. It can end after the turn that started it."""
        if self.background.get(key):
            self.on_event("background_end", "")  # before the command goes: no moment with no command and no new pause
            self.background.pop(key, None)

    def stopped(self, thread):
        """End each command of this thread that works now."""
        for key in [k for k, v in self.commands.items() if v == thread]:
            del self.commands[key]
            self.on_event("command_end", {"key": key, "state": "stopped"})

    def asked(self, n, method, params):
        ask = f"codex-{n}"
        if method in ASKS:
            self.asks[ask] = n
            self.on_event("ask", {"id": ask, "kind": "permission", "title": ASKS[method], "text": str(params.get("command") or params.get("grantRoot") or ""), "why": str(params.get("reason") or "")})
        elif method == "item/tool/requestUserInput":
            self.asks[ask] = n
            self.on_event("ask", {"id": ask, "kind": "questions", "questions": [{"id": q["id"], "question": q["question"], "many": False, "options": q.get("options") or []} for q in params["questions"]]})
        else:
            self.write({"id": n, "error": {"code": -32601, "message": "not supported by shipit home"}})
