"""One conversation with the installed Claude Code. It stays open: one JSON object per line goes in, and one per line comes out.

The events for the owner of this object (on_event): ("delta", text) ("text", text) ("tool", text) ("command", {key, command}) ("command_end", {key, state, output, code, lost}: commands.py) ("ask", ask) ("ask_gone", id)
("model", id of the model that answers) ("busy", bool) ("background_end", "": a command or helper in the background ended) ("size", tokens that the model read) ("error", text) ("sign_in", "") ("closed", "").
"""

import json
import queue
import re
import subprocess
import threading
import uuid
from contextlib import suppress

from commands import file_text
from pictures import TYPES, as_text
from programs import clean_env, find

ANSWER = 15  # seconds that Claude Code gets to change the model


class Refused(ValueError):
    """Claude Code does not take the model."""


def tool_line(name, given):
    """What a tool does, as one short line."""
    what = next((str(given[k]) for k in ("description", "command", "file_path", "pattern", "query", "url") if given.get(k)), "")
    return f"{name}: {' '.join(what.split())[:160]}" if what else name


def command_end(result, meta, more):
    """How a command ended. result: what the agent gets. meta: says why a command did not run. more: the output, or a text for an error."""
    said = result.get("content")
    said = said if isinstance(said, str) else "\n".join(p["text"] for p in said or [] if p.get("type") == "text")
    if meta.get("call_ended") == "stopped_during_run":
        return {"state": "stopped"}
    if meta.get("non_execution_kind"):
        return {"state": "refused", "output": said}
    if result.get("is_error"):
        code = re.match(r"Exit code (\d+)\n?", said)
        return {"state": "failed", "output": said[code.end():] if code else said, "code": int(code[1]) if code else None}
    code, lost = 0, 0
    if isinstance(more, dict) and "stdout" in more:
        code = 1 if more.get("returnCodeInterpretation") else 0  # set for an exit code 1 that is no error, for example grep with no match
        long = file_text(more["persistedOutputPath"]) if more.get("persistedOutputPath") else None
        if more.get("isImage"):
            said = None
        elif long and long[0]:
            said, lost = long
        else:
            said = "\n".join(x for x in (more["stdout"], more.get("stderr")) if x)
    return {"state": "ok", "output": said, "code": code, "lost": lost}


class ClaudeClient:
    @staticmethod
    def new_session():
        """The id of a new conversation: Claude Code takes the one that the app gives."""
        return str(uuid.uuid4())

    def __init__(self, cwd, args, env, session, resume, on_event):
        path = find("claude")
        if not path:
            raise ValueError("Claude Code is not installed on this Mac")
        self.on_event, self.asks, self.lock, self.closing, self.stderr = on_event, {}, threading.Lock(), False, ""
        self.changes = {}  # request -> where its answer goes
        self.background = []  # the commands that work while the agent goes on or waits
        self.behind = set()  # the tool calls of the commands in the background: their output comes later
        self.ended = False  # a result ended the turn, and its "idle" state did not come yet
        command = [path, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
                   "--permission-mode", "auto", "--permission-prompt-tool", "stdio", *(["--resume", session] if resume else ["--session-id", session]), *args]
        self.p = subprocess.Popen(command, cwd=cwd, env={**clean_env(env), "CLAUDE_CODE_EMIT_SESSION_STATE_EVENTS": "1", "CLAUDE_CODE_DISABLE_TERMINAL_TITLE": "1"},
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        self.write({"type": "control_request", "request_id": "start", "request": {"subtype": "initialize", "hooks": None}})
        threading.Thread(target=self.read, daemon=True).start()
        self.errors = threading.Thread(target=self.read_errors, daemon=True)
        self.errors.start()

    def write(self, data):
        with self.lock:
            try:
                self.p.stdin.write(json.dumps(data) + "\n")
                self.p.stdin.flush()
            except (OSError, ValueError) as e:
                raise ValueError("The Claude session ended. Send the message again.") from e

    def send(self, text, images=()):
        """A message while Claude works goes into the work at its next step. images: files."""
        if images:
            text = [*({"type": "image", "source": {"type": "base64", "media_type": TYPES[f.suffix], "data": as_text(f)}} for f in images), *([{"type": "text", "text": text}] if text else [])]
        self.write({"type": "user", "message": {"role": "user", "content": text}, "parent_tool_use_id": None, "session_id": "", "priority": "next"})

    def choose(self, model):
        """Another model for this conversation. Claude uses it from its next step on, also in a turn that works now.
        A ValueError that is not Refused: no answer came, so nobody knows which model it uses."""
        n, said = str(uuid.uuid4()), queue.SimpleQueue()
        self.changes[n] = said
        self.write({"type": "control_request", "request_id": n, "request": {"subtype": "set_model", "model": model}})
        try:
            answer = said.get(timeout=ANSWER)
        except queue.Empty:
            answer = None
        if not answer:
            raise ValueError("Claude Code did not answer")
        if answer.get("subtype") != "success":
            raise Refused(str(answer.get("error") or "Claude Code gave no reason"))

    def interrupt(self):
        self.write({"type": "control_request", "request_id": str(uuid.uuid4()), "request": {"subtype": "interrupt"}})

    def answer(self, ask, reply):
        """reply: {"answers": {question: answer}} for questions, {"allow": bool} for a permission."""
        given = self.asks.pop(ask, None)
        if given is None:
            raise ValueError("This question is not open any more")
        if "answers" in reply:
            result = {"behavior": "allow", "updatedInput": {**given, "answers": reply["answers"]}}
        elif reply.get("allow"):
            result = {"behavior": "allow", "updatedInput": given}
        else:
            result = {"behavior": "deny", "message": "The owner said no. Do not do it another way. Ask the owner what to do."}
        self.write({"type": "control_response", "response": {"subtype": "success", "request_id": ask, "response": result}})

    def close(self):
        self.closing = True
        with suppress(OSError):
            self.p.terminate()

    def read_errors(self):
        for line in self.p.stderr:
            self.stderr = (self.stderr + line)[-600:]

    def read(self):
        for line in self.p.stdout:
            try:
                data = json.loads(line)
            except ValueError:
                continue
            if isinstance(data, dict):
                self.take(data)
        self.p.wait()
        for said in list(self.changes.values()):
            said.put(None)  # no answer comes any more
        self.errors.join(2)
        if not self.closing and self.p.returncode:
            self.on_event("error", f"The Claude session ended. {self.stderr.strip()[-300:]}".strip())
        self.on_event("closed", "")

    def take(self, m):
        kind = m.get("type")
        if m.get("parent_tool_use_id"):  # a helper of the agent. Only its result counts
            return
        if kind == "stream_event":
            delta = m.get("event", {}).get("delta") or {}
            if delta.get("type") == "text_delta":
                self.on_event("delta", delta.get("text", ""))
        elif kind == "assistant":
            if m.get("error") == "authentication_failed":
                self.on_event("sign_in", "")
                return
            if (model := m.get("message", {}).get("model")) and model != "<synthetic>":  # a text of Claude Code itself, for example an error
                self.on_event("model", model)
            u = m.get("message", {}).get("usage") or {}
            if size := sum(u.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")):
                self.on_event("size", size)
            for part in m.get("message", {}).get("content") or []:
                if part.get("type") == "text" and part.get("text", "").strip():
                    self.on_event("text", part["text"])
                elif part.get("type") == "tool_use" and part.get("name") != "AskUserQuestion":
                    given = part.get("input") or {}
                    self.on_event("tool", tool_line(part.get("name", "tool"), given))
                    if part["name"] == "Bash" and given.get("command"):
                        self.on_event("command", {"key": part["id"], "command": given["command"]})
        elif kind == "user":
            self.results(m)
        elif kind == "system" and m.get("subtype") == "task_notification" and m.get("tool_use_id") in self.behind:
            self.behind.discard(m["tool_use_id"])
            code = re.search(r"exit code (\d+)", m.get("summary", ""))
            output, lost = (file_text(m["output_file"]) if m.get("output_file") else None) or (None, 0)
            self.on_event("command_end", {"key": m["tool_use_id"], "state": {"completed": "ok", "failed": "failed"}.get(m.get("status"), "stopped"),
                                          "output": output, "code": int(code[1]) if code else None, "lost": lost})
        elif kind == "control_request":
            self.request(m)
        elif kind == "control_response":
            if said := self.changes.pop(m["response"].get("request_id"), None):
                said.put(m["response"])
        elif kind == "control_cancel_request":
            self.asks.pop(m.get("request_id"), None)
            self.on_event("ask_gone", m.get("request_id"))
        elif kind == "system" and m.get("subtype") == "session_state_changed":
            running = m.get("state") != "idle"
            if running or not self.ended:  # after a result, "idle" is the same end. It can come after the next message
                self.on_event("busy", running)
            self.ended = False
        elif kind == "system" and m.get("subtype") == "background_tasks_changed":
            tasks = m.get("tasks") or []
            if {t.get("task_id") for t in self.background} - {t.get("task_id") for t in tasks}:
                self.on_event("background_end", "")  # before the command goes: no moment with no command and no new pause
            self.background = tasks
        elif kind == "result":
            if m.get("api_error_status") == 401:
                self.on_event("sign_in", "")
            elif m.get("is_error") and m.get("subtype") == "success":  # for example a usage limit
                self.on_event("error", str(m.get("result") or "The turn ended with an error."))
            elif m.get("subtype") not in ("success", "error_during_execution"):  # error_during_execution: the owner stopped it
                self.on_event("error", f"The turn ended early: {m.get('subtype')}")
            self.ended = True
            self.on_event("busy", False)

    def results(self, m):
        """The results of the tools. The chat knows which ones are commands."""
        parts, metas, more = m.get("message", {}).get("content"), {x.get("id"): x for x in m.get("tool_result_meta") or []}, m.get("tool_use_result")
        for part in parts if isinstance(parts, list) else []:
            if part.get("type") != "tool_result":
                continue
            key = part.get("tool_use_id")
            if isinstance(more, dict) and more.get("backgroundTaskId"):
                self.behind.add(key)
            else:
                self.on_event("command_end", {"key": key, **command_end(part, metas.get(key, {}), more)})

    def request(self, m):
        r, ask = m.get("request", {}), m.get("request_id")
        if r.get("subtype") != "can_use_tool":
            self.write({"type": "control_response", "response": {"subtype": "error", "request_id": ask, "error": "not supported"}})
            return
        given = self.asks[ask] = r.get("input") or {}
        if r.get("tool_name") == "AskUserQuestion":
            self.on_event("ask", {"id": ask, "kind": "questions", "questions": [
                {"id": q.get("question", ""), "question": q.get("question", ""), "many": bool(q.get("multiSelect")), "options": q.get("options") or []} for q in given.get("questions") or []]})
        else:
            self.on_event("ask", {"id": ask, "kind": "permission", "title": f"Claude wants to use {r.get('tool_name')}",
                                  "text": str(given.get("command") or json.dumps(given, indent=1))[:4000], "why": str(r.get("decision_reason") or given.get("description") or "")})
