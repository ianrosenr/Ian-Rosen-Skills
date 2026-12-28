"""How much of their plans the owner used. The installed programs give the numbers, with their own login: no model call, no token of the plan.

- Claude: the prompt `/usage`. Claude Code answers it by itself, with `usage_report` (code.claude.com/docs/en/agent-sdk/typescript, SDKUsageReport).
  Only this field counts: when Claude Code gets no numbers, its text shows old ones with no mark.
- Codex: `account/rateLimits/read` of `codex app-server` (its README).

Both ask a server that has its own request limit. So a read comes only every 5 minutes, and later after each failure.
"""

import json
import subprocess
import threading
import time
from contextlib import suppress
from datetime import datetime

from programs import NAMES, clean_env, find

EVERY, MOST = 300, 3600  # seconds between two reads, and the longest wait after failures
SOON = 60  # a limit starts again -> read a little after that, but never earlier than this
TIMEOUT = 60
CLAUDE = ["-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]
CODEX = [{"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "shipit_home", "title": "shipit home", "version": "1.0.0"}, "capabilities": None}},
         {"method": "initialized"}, {"id": 2, "method": "account/rateLimits/read"}]
LENGTHS = {1440: "Daily limit", 10080: "Weekly limit", 43200: "Monthly limit"}  # minutes


def answer(name, args, messages, folder, wanted):
    """Start the program, send it the messages, and return the first line of its output that `wanted` accepts."""
    p = subprocess.Popen([find(name), *args], cwd=folder, env=clean_env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    timer = threading.Timer(TIMEOUT, p.kill)
    timer.start()
    try:
        p.stdin.write("".join(json.dumps(m) + "\n" for m in messages))
        p.stdin.flush()  # it stays open: codex ends when its input ends
        for line in p.stdout:
            if line.startswith("{") and wanted(data := json.loads(line)):
                return data
        raise ValueError("no answer")
    finally:
        with suppress(OSError):
            p.stdin.close()  # both programs end now, and first write what they must
        with suppress(subprocess.TimeoutExpired):
            p.wait(5)
        timer.cancel()
        p.kill()
        p.wait()
        p.stdout.close()


def claude(folder):
    ask = {"type": "user", "message": {"role": "user", "content": "/usage"}, "parent_tool_use_id": None, "session_id": ""}
    said = answer("claude", CLAUDE, [ask], folder, lambda m: m.get("type") == "result" or "usage_report" in m)
    return [{"name": claude_name(x), "percent": x.get("percent"), "resets": x.get("resets_at") and datetime.fromisoformat(x["resets_at"]).timestamp()} for x in said["usage_report"]["rate_limits"]["limits"]]


def claude_name(x):
    """The names that `/usage` shows."""
    scope = x.get("scope") or {}
    of = (scope.get("model") or scope.get("surface") or {}).get("display_name")
    if x["kind"] == "session":
        return "Current session"
    if x["group"] == "weekly":
        return f"Current week ({of or 'all models'})" if of or x["kind"] == "weekly_all" else "Current week"
    return " ".join([x["kind"].replace("_", " ").capitalize(), *([f"({of})"] if of else [])])


def codex(folder):
    said = answer("codex", ["app-server", "--listen", "stdio://"], CODEX, folder, lambda m: m.get("id") == 2)["result"]
    out = []
    for key, x in (said.get("rateLimitsByLimitId") or {"codex": said["rateLimits"]}).items():
        for w in filter(None, (x.get("primary"), x.get("secondary"))):
            minutes = w.get("windowDurationMins")
            name = LENGTHS.get(minutes) or (f"{minutes / 60:g}h limit" if minutes else "Limit")
            out.append({"name": name if key == "codex" else f"{x.get('limitName') or key}: {name}", "percent": w.get("usedPercent"), "resets": w.get("resetsAt")})
    return out


READ = {"claude": claude, "codex": codex}


class Usage:
    """The last numbers of each provider: {limits, at, error}. limits is None before the first answer. changed: called with (name, error) after each read."""

    def __init__(self, folder, changed):
        self.folder, self.changed, self.all, self.lock = folder, changed, {}, threading.Lock()

    def about(self, name):
        x = self.all.get(name) or {}
        return {"limits": x.get("limits"), "at": x.get("at"), "error": x.get("error", "")}

    def look(self, names):
        """Start a read for each provider whose time came. It does not wait for the answer."""
        for name in names:
            with self.lock:
                x = self.all.setdefault(name, {"next": 0, "fails": 0, "busy": False})
                if x["busy"] or time.time() < x["next"]:
                    continue
                x["busy"] = True
            threading.Thread(target=self.read, args=(name, x), daemon=True).start()

    def read(self, name, x):
        try:
            limits, error = READ[name](self.folder), ""
        except Exception:  # signed out, no network, too many requests, or an answer with another shape. No number is better than a wrong one
            limits, error = None, f"{NAMES[name]} did not give the numbers."
        now = time.time()
        if error:
            x["fails"] += 1
            x.update(error=error, next=now + min(EVERY * 2 ** x["fails"], MOST))
        else:
            again = [r["resets"] + 5 for r in limits if r["resets"] and r["resets"] > now]
            x.update(limits=limits, at=now, error="", fails=0, next=max(now + SOON, min([now + EVERY, *again])))
        x["busy"] = False
        if self.all.get(name) is x:  # else the owner signed in or out in the meantime
            self.changed(name, error)

    def forget(self, name):
        """The numbers of another login do not count."""
        self.all.pop(name, None)
