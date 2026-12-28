"""One conversation with the installed Codex, through `codex app-server`: one JSON object per line. It gives the same events as claude_client.py.

The start of the program and its first messages follow Infinitary (appServer.ts), MIT: LICENSE-infinitary.
"""

import itertools
import json
import subprocess
import threading
from contextlib import suppress

from programs import clean_env, find

ASKS = {"item/commandExecution/requestApproval": "Codex wants to run a command", "item/fileChange/requestApproval": "Codex wants to change files"}


class CodexClient:
    def __init__(self, cwd, rules, thread, on_event, on_thread):
        """thread: the id of an earlier conversation, or None. on_thread: gets the id of a new one."""
        path = find("codex")
        if not path:
            raise ValueError("Codex is not installed on this Mac")
        self.on_event, self.on_thread, self.thread, self.turn, self.model, self.sees = on_event, on_thread, None, None, "", None  # sees: if the model can see images
        self.ids, self.lock, self.asks, self.waiting, self.starting, self.closing = itertools.count(1), threading.Lock(), {}, {}, [], False
        self.order, self.listing = threading.RLock(), False  # order: one thread at a time sends from the queue `starting`
        self.p = subprocess.Popen([path, "app-server", "--listen", "stdio://"], cwd=cwd, env=clean_env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        threading.Thread(target=self.read, daemon=True).start()
        self.request("initialize", {"clientInfo": {"name": "shipit_home", "title": "shipit home", "version": "1.0.0"}, "capabilities": None}, lambda r: None)
        self.write({"method": "initialized"})
        limits = {"cwd": str(cwd), "sandbox": "workspace-write", "approvalPolicy": "on-request", "developerInstructions": rules}
        self.request("thread/resume" if thread else "thread/start", {**limits, **({"threadId": thread} if thread else {})}, self.opened)

    def write(self, data):
        with self.lock:
            try:
                self.p.stdin.write(json.dumps(data) + "\n")
                self.p.stdin.flush()
            except (OSError, ValueError) as e:
                raise ValueError("The Codex session ended. Send the message again.") from e

    def request(self, method, params, done, failed=lambda: None):
        n = next(self.ids)
        self.waiting[n] = done, failed
        self.write({"id": n, "method": method, "params": params})

    def opened(self, result):
        with self.lock:
            self.thread, self.model = result["thread"]["id"], result.get("model", "")
        self.on_thread(self.thread)
        self.drain()

    def listed(self, result):
        """The models that Codex knows. A model with no inputModalities can see images (documentation of the app-server)."""
        self.sees = all("image" in (m.get("inputModalities") or ["image"]) for m in result.get("data", []) if m.get("model") == self.model)
        self.listing = False
        self.drain()

    def not_listed(self):
        """The message that asked for the list does not go. The later messages do."""
        with self.order:
            self.starting.pop(0)
            self.listing = False
            self.drain()

    def send(self, text, images=()):
        """images: files."""
        with self.order:
            self.starting.append((text, images))
            self.drain()

    def drain(self):
        """Send in the order of the chat. Each message waits for the thread. A message with an image, and each one after it, waits for the list of models."""
        with self.order:
            while self.thread and self.starting:
                text, images = self.starting[0]
                if images and self.sees is None:
                    if not self.listing:
                        self.listing = True
                        self.request("model/list", {"includeHidden": True}, self.listed, self.not_listed)
                    return
                self.starting.pop(0)
                self.give(text, images)

    def give(self, text, images):
        if images and not self.sees:  # no image gets lost without a message
            self.on_event("error", f"The Codex model {self.model} cannot see images, so Codex did not get this message. Send it with no image, or use a Claude chat.")
            self.on_event("busy", bool(self.turn))
            return
        given = {"threadId": self.thread, "input": [*({"type": "localImage", "path": str(f)} for f in images), *([{"type": "text", "text": text, "text_elements": []}] if text else [])]}
        if self.turn:
            self.request("turn/steer", {**given, "expectedTurnId": self.turn}, lambda r: None)
        else:
            self.request("turn/start", given, lambda r: None)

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
        if not method:
            done, failed = self.waiting.pop(m.get("id"), (None, None))
            if m.get("error"):
                self.on_event("error", f"Codex: {m['error'].get('message', 'error')}")
                self.on_event("busy", bool(self.turn))
                if failed:
                    failed()
            elif done:
                done(m.get("result") or {})
        elif "id" in m:
            self.asked(m["id"], method, params)
        elif method == "turn/started":
            self.turn = params["turn"]["id"]
            self.on_event("busy", True)
        elif method == "turn/completed":
            self.turn = None
            if error := params["turn"].get("error"):
                signed_out = error.get("codexErrorInfo") == "unauthorized"
                self.on_event("sign_in" if signed_out else "error", "" if signed_out else str(error.get("message") or "The turn ended with an error."))
            self.on_event("busy", False)
        elif method == "item/agentMessage/delta":
            self.on_event("delta", params.get("delta", ""))
        elif method == "item/completed" and params["item"]["type"] == "agentMessage" and params["item"].get("text", "").strip():
            self.on_event("text", params["item"]["text"])
        elif method == "item/started" and params["item"]["type"] == "commandExecution":
            self.on_event("tool", f"Command: {' '.join(params['item'].get('command', '').split())[:160]}")
        elif method == "item/started" and params["item"]["type"] == "fileChange":
            self.on_event("tool", "Edit files")
        elif method == "serverRequest/resolved":
            ask = f"codex-{params.get('requestId')}"
            self.asks.pop(ask, None)
            self.on_event("ask_gone", ask)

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
