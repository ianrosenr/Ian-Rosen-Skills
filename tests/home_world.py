"""A false `claude`, `codex` and `gh`, and one repo with a plan, for the tests of the app (home/)."""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "home"), str(ROOT / "skills" / "shipit")]
from build_world import HOOKS_LIST  # noqa: E402

PLAN = """# Plan
### Chunk 1: Base | status: ready
- [ ] T-1: Login page: a form | done: it works (after: none)
- [ ] T-2: Delete old files | done: gone (after: none)
- [ ] T-3: Make an account (owner task) | done: it is there (after: none)
- [ ] T-4: Search | done: finds (after: none)
"""
URL = "https://github.com/me/app/pull/7"
PR = {"number": 7, "title": "T-1: Login page", "url": URL, "headRefName": "t-1-login", "headRefOid": "abc123", "additions": 40, "deletions": 3, "changedFiles": 2, "mergeable": "MERGEABLE",
      "statusCheckRollup": [{"status": "COMPLETED", "conclusion": "SUCCESS"}], "body": "## Summary\nA **form** for the login.\n\n| Result | Proof |\n|---|---|\n| It opens | `pytest` |\n\n<img src=x onerror=alert(1)>", "isDraft": False, "isCrossRepository": False}
RESULT = {"repo": "me/app", "titles": {"T-1": "Login page", "T-2": "Delete old files"}, "items": [
    {"item": "T-1", "state": "PR", "detail": f"{URL} | you review it: large: 433 changed code lines", "why": ["large: 433 changed code lines"], "gaps": []},
    {"item": "T-2", "state": "needs you", "detail": "answer the questions: run /irs:implementme T-2 in /w/app-worktrees/T-2; then /irs:shipit in /w/app. Found under Questions: Which files?"}]}

# What both programs do with the two messages of home/compact.py. COMPACT: what goes wrong.
COMPACT = r'''
def compact(t, text, end, size, tool, wait):
    """True when t is a message of a compaction."""
    how, first = os.environ.get("COMPACT", ""), "Use exactly these headings" in t
    if not first and "Answer now with one word: Ready" not in t:
        return False
    if how in (("crash",) if first else ("crash later",)):
        sys.exit(3)
    if how == "wait" and first:
        wait(); return True
    if how == "work" and not first:
        tool(); return True
    size(50000 if first else 60000 if how == "large" else 9000)
    text("I cannot." if how == "bad" else "Here it is.\n" + "\n".join("## " + x + "\nfact " + x for x in ("Goal", "Decisions of the owner", "Done", "Open", "Files and branches", "Open questions", "Other facts")) if first else "Ready")
    end(); return True
'''
CLAUDE = r'''#!/usr/bin/env python3
import json, os, sys, time
''' + COMPACT + r'''
if sys.argv[1:3] == ["auth", "status"]:
    print(json.dumps({"loggedIn": True, "subscriptionType": "max"})); sys.exit()
say = lambda o: print(json.dumps(o), flush=True)
MODELS = {"opus": "claude-opus-5-6", "sonnet": "claude-sonnet-5-6", "gone": "claude-gone-1"}
real = lambda m: MODELS.get(m, m)
model = real(sys.argv[sys.argv.index("--model") + 1]) if "--model" in sys.argv else ""
with open(os.environ["LOG"], "a") as f:
    f.write(json.dumps({"claude": sys.argv[1:], "role": os.environ.get("IRS_ROLE"), "app_chat": os.environ.get("IRS_HOME_CHAT"), "key": os.environ.get("ANTHROPIC_API_KEY"), "cwd": os.getcwd()}) + "\n")
def text(t):
    for part in (t[:3], t[3:]):
        say({"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": part}}})
    say({"type": "assistant", "message": {"model": model, "content": [{"type": "text", "text": t}]}})
late = []  # an idle state that comes late: just before the next message
def end(**more):
    say({"type": "result", "subtype": "success", "is_error": False, **more})
    idle = {"type": "system", "subtype": "session_state_changed", "state": "idle"}
    late.append(idle) if json.load(open(os.environ["USAGE"])).get("late_idle") else say(idle)
for line in sys.stdin:
    m = json.loads(line)
    if m["type"] == "control_request" and m["request"]["subtype"] == "initialize":
        say({"type": "control_response", "response": {"subtype": "success", "request_id": m["request_id"], "response": {"models": [
            {"value": "default", "resolvedModel": "claude-opus-5-6", "displayName": "Default (recommended)", "supportsAutoMode": True}, {"value": "opus", "resolvedModel": "claude-opus-5-6", "displayName": "Opus 5.6", "supportsAutoMode": True},
            {"value": "sonnet", "resolvedModel": "claude-sonnet-5-6", "displayName": "Sonnet 5.6", "supportsAutoMode": True}, {"value": "gone", "resolvedModel": "claude-gone-1", "displayName": "Gone 1", "supportsAutoMode": True},
            {"value": "claude-haiku-4-5", "resolvedModel": "claude-haiku-4-5", "displayName": "Haiku 4.5"}]}}})
    elif m["type"] == "control_request" and m["request"]["subtype"] == "set_model":
        if m["request"]["model"] == "gone":
            say({"type": "control_response", "response": {"subtype": "error", "request_id": m["request_id"], "error": "Model 'gone' not found"}}); continue
        model = real(m["request"]["model"])
        say({"type": "control_response", "response": {"subtype": "success", "request_id": m["request_id"], "response": {"model": model}}})
    elif m["type"] == "user":
        while late:
            say(late.pop())
        t = m["message"]["content"]
        if isinstance(t, list):  # images
            t = " ".join(p["text"] if p["type"] == "text" else f"<{p['source']['media_type']} {p['source']['data']}>" for p in t)
        if t == "/usage":
            limits = json.load(open(os.environ["USAGE"]))["claude"]
            say({"type": "assistant", "message": {"model": "<synthetic>", "content": [{"type": "text", "text": "Current session: 99% used"}]}, "usage_report": {"session": {}, "rate_limits": {"limits": limits}}})
            end(); continue
        if t.startswith("HOLD"):  # it waits in the program: a test starts its turn
            continue
        say({"type": "system", "subtype": "session_state_changed", "state": "running"})
        size = lambda n: say({"type": "assistant", "message": {"usage": {"input_tokens": 1, "cache_read_input_tokens": n - 1}, "content": []}})
        tool = lambda: say({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "c1", "name": "Bash", "input": {"command": "ls"}}]}})
        if "claude" in json.load(open(os.environ["USAGE"])).get("full", []):  # the plan of the owner has no usage left (the texts of Claude Code)
            if "HALF" in t:
                tool()
            say({"type": "assistant", "message": {"model": "<synthetic>", "content": [{"type": "text", "text": "You've hit your session limit · resets 3pm"}]}})
            end(is_error=True, result="You've hit your session limit · resets 3pm|" + str(int(time.time()) + 7200))
        elif compact(t, text, end, size, tool, lambda: None):
            pass
        elif "BACKGROUND" in t:
            say({"type": "system", "subtype": "background_tasks_changed", "tasks": [{"task_id": "b1"}]}); text("It works."); end()
        elif "ASK" in t:
            say({"type": "control_request", "request_id": "q1", "request": {"subtype": "can_use_tool", "tool_name": "AskUserQuestion", "input": {"questions": [{"question": "Which color?", "options": [{"label": "Red", "description": "Warm"}, {"label": "Blue", "description": "Cold"}]}]}}})
        elif "RUN" in t:
            say({"type": "control_request", "request_id": "p1", "request": {"subtype": "can_use_tool", "tool_name": "Bash", "input": {"command": "rm x"}}})
        elif "PROPOSE" in t:
            text("The PR is open.\n\nDo you want me to make a **test repo**?"); end()
        elif "SIGNEDOUT" in t:
            end(is_error=True, api_error_status=401)
        elif "CRASH" in t:
            sys.stderr.write("boom\n"); sys.exit(3)
        elif "WAIT" in t:
            say({"type": "assistant", "message": {"model": model, "content": [{"type": "tool_use", "name": "Bash", "input": {"description": "Wait"}}]}})
        elif model == "claude-gone-1":
            end(is_error=True, result="There's an issue with the selected model (gone). It may not exist or you may not have access to it.")
        elif "SHELL" in t:  # the messages of Claude Code 2.1.358
            for n, (command, content, error, meta, more) in enumerate(json.loads(t.split("SHELL ")[1])):
                say({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"{len(t)}-{n}", "name": "Bash", "input": {"command": command}}]}})
                if content is not None:
                    say({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"{len(t)}-{n}", "content": content, "is_error": error}]}, "tool_result_meta": [{"id": f"{len(t)}-{n}", **meta}], "tool_use_result": more})
                if isinstance(more, dict) and more.get("backgroundOutputPath"):
                    say({"type": "system", "subtype": "task_notification", "tool_use_id": f"{len(t)}-{n}", "status": "failed", "output_file": more["backgroundOutputPath"], "summary": "Background command failed with exit code 3"})
            end()
        elif t.startswith(("/irs:grill", "/irs:architecture")):
            text("This session is about **the search of the app**: what a person can find, and how.\n\nTell me everything you have in mind about this: what you want or don't want. Any order, any length, or 'nothing'."); end()
        elif t.startswith("/irs:ready"):
            text("The chunk passes all checks. No blocker.\n\nMark the chunk ready and merge its plan PR?"); end()
        elif os.environ.get("IRS_ROLE") in ("grill", "architecture"):
            text("**Where does the search look?** For example, a person types `milk`.\n\n- **Titles only:** fast and simple. A note with `milk` in its text does not show.\n- **Titles and text:** finds more. It needs an index, which is more work.\n\nI recommend titles and text, because notes have short titles.\n\nDo you want titles only, or titles and text?"); end()
        else:
            say({"type": "assistant", "message": {"model": model, "content": [{"type": "tool_use", "name": "Bash", "input": {"description": "Look"}}]}})
            text("You said: " + t); end()
    elif m["type"] == "control_response":
        if "claude" in json.load(open(os.environ["USAGE"])).get("full", []):  # the limit comes after the answer of the owner
            end(is_error=True, result="You've hit your session limit"); continue
        text("Reply: " + json.dumps(m["response"]["response"])); end()
    elif m["type"] == "control_request" and m["request"]["subtype"] == "interrupt":
        say({"type": "result", "subtype": "error_during_execution", "is_error": True}); say({"type": "system", "subtype": "session_state_changed", "state": "idle"})
'''
CODEX = r'''#!/usr/bin/env python3
import json, os, sys, time
''' + HOOKS_LIST.split("if sys.argv")[0] + COMPACT + r'''
usage = json.load(open(os.environ["USAGE"]))["codex"]
if sys.argv[1:] == ["login", "status"]:
    if usage:
        sys.stderr.write("Logged in using ChatGPT\n"); sys.exit()
    sys.stderr.write("Not logged in\n"); sys.exit(1)
say = lambda o: print(json.dumps(o), flush=True)
model = "gpt-x" if os.environ.get("BLIND") else "gpt-a"
held = []  # not in the log yet: a program that only gets the question about its hooks is not a chat
def log(row):
    held.append(json.dumps(row) + "\n")
    if "codex" in row and row["codex"].get("method") not in ("initialize", "initialized", "hooks/list"):
        with open(os.environ["LOG"], "a") as f:
            f.writelines(held)
        held.clear()
log({"codex_start": {"args": sys.argv[1:], "role": os.environ.get("IRS_ROLE"), "no_push": os.environ.get("IRS_NO_PUSH"), "no_edit": os.environ.get("IRS_NO_EDIT"), "pushurl": os.environ.get("GIT_CONFIG_VALUE_0"), "token": os.environ.get("IRS_HOME_TOKEN"), "key": os.environ.get("OPENAI_API_KEY")}})
for line in sys.stdin:
    m = json.loads(line)
    log({"codex": m})
    how = m.get("method")
    if how == "hooks/list":
        say({"id": m["id"], "result": hooks_list()})
    if how in ("turn/start", "turn/steer"):  # images
        m["params"]["input"] = [p for p in m["params"]["input"] if p["type"] == "text"] or [{"text": ""}]
    if how in ("thread/start", "thread/resume", "turn/start"):
        model = m["params"].get("model", model)
    if how in ("thread/start", "thread/resume"):
        started = sum('"thread/start"' in x for x in open(os.environ["LOG"]))
        say({"id": m["id"], "result": {"thread": {"id": m["params"].get("threadId") or f"th-{started}"}, "model": model}})
    elif how == "thread/read":
        say({"id": m["id"], "result": {"thread": {"id": "th-1", "model": model}}})
    elif how == "model/list":
        time.sleep(float(os.environ.get("SLOW_LIST", 0)))  # the next messages arrive before the answer
        if os.environ.get("NO_LIST"):
            say({"id": m["id"], "error": {"message": "no list"}}); continue
        say({"id": m["id"], "result": {"data": [{"model": "gpt-a", "displayName": "GPT-A", "hidden": False, "isDefault": True}, {"model": "gpt-b", "displayName": "GPT-B", "hidden": False, "isDefault": False}, {"model": "gpt-secret", "displayName": "x", "hidden": True, "isDefault": False},
            {"model": "other", "displayName": "x", "hidden": True, "isDefault": False, "inputModalities": ["text"]}, {"model": "gpt-x", "displayName": "x", "hidden": True, "isDefault": False, "inputModalities": ["text"] if os.environ.get("BLIND") else ["text", "image"]}]}})
    elif how == "config/read":
        say({"id": m["id"], "result": {"config": {"model": None, "mcp_servers": {"mail": {}}}}})
    elif how == "turn/start":
        say({"id": m["id"], "result": {}}); say({"method": "turn/started", "params": {"turn": {"id": "tu-1"}}})
        t = m["params"]["input"][0]["text"]
        item = lambda how, **x: say({"method": f"item/{how}", "params": {"item": x}})
        if "codex" in json.load(open(os.environ["USAGE"])).get("full", []):  # the plan of the owner has no usage left (the text of Codex 0.166.0)
            if "HALF" in t:
                item("started", type="commandExecution", id="c1", command="ls")
            say({"method": "turn/completed", "params": {"turn": {"id": "tu-1", "status": "failed", "error": {"message": "You've hit your usage limit. Try again at 3:00 PM."}}}})
        elif compact(t, lambda x: item("completed", type="agentMessage", text=x), lambda: say({"method": "turn/completed", "params": {"turn": {"id": "tu-1", "error": None}}}),
                   lambda n: say({"method": "thread/tokenUsage/updated", "params": {"tokenUsage": {"last": {"inputTokens": n}}}}), lambda: item("started", type="commandExecution", id="c1", command="ls"), lambda: None):
            pass
        elif "SHELL" in t:  # the messages of Codex 0.166.0
            for n, more in enumerate(json.loads(t.split("SHELL ")[1])):
                item = {"type": "commandExecution", "id": f"exec-{n}", "command": f"/bin/zsh -lc 'c{n}'", "status": "inProgress", "aggregatedOutput": None, "exitCode": None}
                say({"method": "item/started", "params": {"item": item}})
                if more:
                    say({"method": "item/completed", "params": {"item": {**item, **more}}})
        elif "WAIT" in t:
            pass
        elif "BACKGROUND" in t:
            item("started", type="commandExecution", id="c1", command="sleep 99"); item("completed", type="agentMessage", text="It works."); say({"method": "turn/completed", "params": {"turn": {"id": "tu-1", "error": None}}})
        elif "RUN" in t:
            say({"id": 90, "method": "item/commandExecution/requestApproval", "params": {"command": "gh pr merge 7", "reason": "network"}})
        elif "PROPOSE" in m["params"]["input"][0]["text"]:
            say({"method": "item/completed", "params": {"item": {"type": "agentMessage", "text": "Which color do you want?"}}}); say({"method": "turn/completed", "params": {"turn": {"id": "tu-1", "error": None}}})
        else:
            say({"method": "item/agentMessage/delta", "params": {"delta": "Hel"}})
            say({"method": "item/completed", "params": {"item": {"type": "agentMessage", "text": "Hello"}}}); say({"method": "turn/completed", "params": {"turn": {"id": "tu-1", "error": None}}})
    elif how == "turn/interrupt":
        say({"method": "turn/completed", "params": {"turn": {"id": "tu-1", "status": "interrupted", "error": None}}})
    elif how == "account/rateLimits/read":
        say({"id": m["id"], **usage})
    elif how == "turn/steer" and "LATE" in m["params"]["input"][0]["text"]:  # the turn ended before the message came
        say({"method": "turn/completed", "params": {"turn": {"id": "tu-1", "error": None}}}); say({"id": m["id"], "error": {"code": -32600, "message": "no active turn to steer"}})
    elif m.get("id") == 90 and "codex" in json.load(open(os.environ["USAGE"])).get("full", []):  # the limit comes after the answer of the owner
        say({"method": "turn/completed", "params": {"turn": {"id": "tu-1", "status": "failed", "error": {"message": "You've hit your usage limit."}}}})
    elif m.get("id") == 90:
        say({"method": "item/completed", "params": {"item": {"type": "agentMessage", "text": m["result"]["decision"]}}}); say({"method": "turn/completed", "params": {"turn": {"id": "tu-1", "error": None}}})
    elif "id" in m:
        say({"id": m["id"], "result": {}})
'''
GH = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
with open(os.environ["LOG"], "a") as f:
    f.write(json.dumps({"gh": sys.argv[1:]}) + "\n")
if sys.argv[1:3] == ["pr", "create"]:
    prs, a = json.load(open(os.environ["PRS"])), sys.argv
    with open(os.environ["PRS"] + ".made", "a") as f:
        f.write("x")
    number = 30 + os.path.getsize(os.environ["PRS"] + ".made")  # GitHub never gives a number two times
    head = subprocess.run(["git", "rev-parse", "origin/" + a[a.index("--head") + 1]], capture_output=True, text=True).stdout.strip()
    json.dump([*prs, {"number": number, "state": "OPEN", "isDraft": "--draft" in a, "headRefOid": head, "statusCheckRollup": [{"conclusion": "SUCCESS"}]}], open(os.environ["PRS"], "w"))
    print(f"https://github.com/me/app/pull/{number}")
if sys.argv[1:3] in (["pr", "view"], ["pr", "ready"]):
    prs = json.load(open(os.environ["PRS"]))
    p = next((p for p in prs if str(p["number"]) == sys.argv[3]), None)
    if p and sys.argv[2] == "view":
        print(json.dumps({"state": "OPEN", **p}))
    elif p:
        p["isDraft"] = "--undo" in sys.argv
        json.dump(prs, open(os.environ["PRS"], "w"))
if sys.argv[1:3] == ["pr", "list"] and "all" not in sys.argv:
    if os.environ.get("GH_AWAY"):
        sys.exit("error connecting to api.github.com")
    print(open(os.environ["MERGED" if "merged" in sys.argv else "PRS"]).read())
if sys.argv[1:3] == ["pr", "checks"]:
    print(json.dumps([{"name": "tests", "bucket": "pass", "link": ""}]))
if sys.argv[1:3] == ["pr", "merge"]:  # then GitHub does not list it any more
    if os.environ.get("MERGE_NO"):
        sys.exit("a review is required")
    left = [p for p in json.load(open(os.environ["PRS"])) if str(p["number"]) != sys.argv[3]]
    json.dump(left, open(os.environ["PRS"], "w"))
if sys.argv[1:3] == ["pr", "view"] and sys.argv[3].startswith("https://") or sys.argv[1:3] == ["pr", "list"] and "all" in sys.argv:
    seen = os.environ["PRS"] + ".seen"  # {"states": {PR address: state}, "all": [the PRs of each state]}. No file: GitHub gives no answer
    if not os.path.exists(seen):
        sys.exit("error connecting to api.github.com")
    seen = json.load(open(seen))
    print(json.dumps({"state": seen["states"].get(sys.argv[3], "OPEN")} if sys.argv[2] == "view" else seen.get("all", [])))
    sys.exit()
if sys.argv[1:3] == ["api", "user"]:
    print("me")
'''


def claude_limit(kind, percent, hours, model=None):
    at = datetime.fromtimestamp(int(time.time()) + hours * 3600, timezone.utc).isoformat()
    return {"kind": kind, "group": "session" if kind == "session" else "weekly", "percent": percent, "resets_at": at, "scope": model and {"model": {"display_name": model}, "surface": None}, "severity": "normal", "is_active": False}


def codex_limits(first, second, hours=3):
    now = int(time.time())
    x = {"limitId": "codex", "limitName": None, "primary": {"usedPercent": first, "windowDurationMins": 300, "resetsAt": now + hours * 3600}, "secondary": {"usedPercent": second, "windowDurationMins": 10080, "resetsAt": now + 90 * 3600}}
    return {"result": {"rateLimits": x, "rateLimitsByLimitId": {"codex": x}}}


class World:
    def __init__(self, tmp):
        self.root, self.app, self.log, self.prs = tmp / "w", tmp / "w" / "app", tmp / "log", tmp / "prs.json"
        self.merged = tmp / "merged.json"
        self.app.mkdir(parents=True)
        self.log.touch()
        self.usage = tmp / "usage.json"
        self.set_usage([claude_limit("session", 62, 2), claude_limit("weekly_all", 35, 100), claude_limit("weekly_scoped", 88, 100, "Fable")], codex_limits(17, 48))
        self.set_prs([PR])
        self.set_merged([])
        for name, text in (("claude", CLAUDE), ("codex", CODEX), ("gh", GH)):
            file = tmp / "bin" / name
            file.parent.mkdir(exist_ok=True)
            file.write_text(text)
            file.chmod(0o755)
        self.env = {"PATH": f"{tmp / 'bin'}{os.pathsep}{os.environ['PATH']}", "LOG": str(self.log), "PRS": str(self.prs), "MERGED": str(self.merged), "USAGE": str(self.usage), "HOME": str(tmp / "me"), "ANTHROPIC_API_KEY": "secret",
                    "GIT_ALLOW_PROTOCOL": "file"}  # no test asks GitHub
        (self.app / "plan.md").write_text(PLAN)
        for args in (["init", "-q", "-b", "main"], ["remote", "add", "origin", "https://github.com/me/app.git"]):
            subprocess.run(["git", *args], cwd=self.app, check=True)
        (self.app / ".git" / "shipit").mkdir()
        self.set_result(RESULT)

    def set_prs(self, prs):
        self.prs.write_text(json.dumps(prs))

    def set_merged(self, prs):
        self.merged.write_text(json.dumps(prs))

    def set_full(self, *names):
        """The providers whose plan has no usage left: each turn of their program ends with that error."""
        self.usage.write_text(json.dumps({**json.loads(self.usage.read_text()), "full": names}))

    def set_late_idle(self):
        """The false claude says that a turn ended only when the next message is there already."""
        self.usage.write_text(json.dumps({**json.loads(self.usage.read_text()), "late_idle": True}))

    def set_usage(self, claude, codex):
        """claude: the rows of the usage report. None: Claude Code got no numbers. codex: the answer of codex. None: signed out."""
        self.usage.write_text(json.dumps({"claude": claude, "codex": codex}))

    def set_result(self, result):
        (self.app / ".git" / "shipit" / "wave-result.json").write_text(json.dumps(result))

    def calls(self, name):
        return [x[name] if name != "claude" else x for x in map(json.loads, self.log.read_text().splitlines()) if name in x]
