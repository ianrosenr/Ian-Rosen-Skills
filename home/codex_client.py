"""One conversation with the installed Codex, through `codex app-server`: one JSON object per line. It gives the same events as claude_client.py.

The start of the program and its first messages follow Infinitary (appServer.ts), MIT: LICENSE-infinitary.
"""

import itertools
import json
import re
import subprocess
import threading
from contextlib import suppress

from programs import clean_env, find

ASKS = {"item/commandExecution/requestApproval": "Codex wants to run a command", "item/fileChange/requestApproval": "Codex wants to change files"}


class CodexClient:
    def __init__(self, cwd, rules, thread, on_event, on_thread, tools=True):
        """thread: the id of an earlier conversation, or None. on_thread: gets the id of a new one. tools: False -> it can change nothing, and has no MCP server, app, plugin or web search."""
        path = find("codex")
        if not path:
            raise ValueError("Codex is not installed on this Mac")
        self.on_event, self.on_thread, self.thread, self.turn = on_event, on_thread, None, None
        self.ids, self.lock, self.asks, self.waiting, self.starting, self.closing = itertools.count(1), threading.Lock(), {}, {}, [], False
        self.background = {}  # {command or helper agent that did not end, also after the end of a turn: its thread}
        self.p = subprocess.Popen([path, "app-server", "--listen", "stdio://"], cwd=cwd, env=clean_env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        threading.Thread(target=self.read, daemon=True).start()
        self.request("initialize", {"clientInfo": {"name": "shipit_home", "title": "shipit home", "version": "1.0.0"}, "capabilities": None}, lambda r: None)
        self.write({"method": "initialized"})
        limits = {"cwd": str(cwd), "sandbox": "workspace-write" if tools else "read-only", "approvalPolicy": "on-request" if tools else "never", "developerInstructions": rules}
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

    def request(self, method, params, done):
        n = next(self.ids)
        self.waiting[n] = done
        self.write({"id": n, "method": method, "params": params})

    def opened(self, result):
        with self.lock:
            self.thread = result["thread"]["id"]
            texts, self.starting = self.starting, []
        self.on_thread(self.thread)
        for text in texts:
            self.send(text)

    def send(self, text):
        with self.lock:
            if not self.thread:
                self.starting.append(text)
                return
        given = {"threadId": self.thread, "input": [{"type": "text", "text": text, "text_elements": []}]}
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
        thread = params.get("threadId") or self.thread  # a helper agent has its own thread
        if not method:
            done = self.waiting.pop(m.get("id"), None)
            if m.get("error"):
                self.on_event("error", f"Codex: {m['error'].get('message', 'error')}")
                self.on_event("busy", bool(self.turn))
            elif done:
                done(m.get("result") or {})
        elif "id" in m:
            self.asked(m["id"], method, params)
        elif method == "turn/started" and thread != self.thread:
            self.background[thread] = thread
        elif method == "turn/completed" and thread != self.thread:  # the turn of the main agent goes on
            self.background.pop(thread, None)
            if params["turn"].get("status") == "interrupted":
                self.background = {k: v for k, v in self.background.items() if v != thread}
        elif method == "turn/started":
            self.turn = params["turn"]["id"]
            self.on_event("busy", True)
        elif method == "turn/completed":
            self.turn = None
            if params["turn"].get("status") == "interrupted":  # Codex gives no end for a command that the owner stopped
                self.background = {k: v for k, v in self.background.items() if v != thread}  # a helper agent goes on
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
            self.background.pop(params["item"]["id"], None)
        elif method == "item/started" and params["item"]["type"] == "commandExecution":
            self.background[params["item"]["id"]] = thread
            self.on_event("tool", f"Command: {' '.join(params['item'].get('command', '').split())[:160]}")
        elif method == "item/started" and params["item"]["type"] in ("mcpToolCall", "dynamicToolCall", "webSearch", "collabAgentToolCall", "subAgentActivity"):
            self.on_event("tool", f"Tool: {params['item'].get('tool') or ('helper agent' if params['item']['type'] == 'subAgentActivity' else 'web search')}")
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
