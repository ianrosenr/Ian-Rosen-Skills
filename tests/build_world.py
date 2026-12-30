"""A temporary app repo with a fake `claude`, a fake `codex` and a fake `gh`, for the free tests of skills/shipit/build.py. It is not a test file.

The fake agent finds its label in the prompt (`out: <R>/impl-1.json`) and does what cfg.json says for that label:
  files: {path: text or null (delete)} to commit, dirty: files to change with no commit, answer: its JSON (null: it writes none), sleep: seconds,
  resumed: its JSON when shipit asks again, fail: the session ends with an error.
The security agent has the label security-1, and its answer is its last reply. `calls()` leaves it out: it runs at the same time as review-1.
A planning session writes IMPLEMENTME.md.
The fake `codex` does the same work as the fake `claude`. It prints the events of `codex exec --json`, and `tokens` in cfg.json is what it reports.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

SHIPIT = Path(__file__).resolve().parents[1] / "skills" / "shipit"

FAKE_CLAUDE = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys, time
from pathlib import Path
tmp, prompt = Path(os.environ["FAKE"]), sys.stdin.read()
git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout.strip()
resumed = "--resume" in sys.argv
if "ME" not in globals():  # what only this program does. The fake of another program has its own
    ME = "claude"
    def blocked(tool, given):
        """True when a hook of the plugin stops the tool call, or when the session does not have the tool."""
        root = sys.argv[sys.argv.index("--plugin-dir") + 1]
        if not {tool, *(["Write"] if tool == EDIT else [])} & set(sys.argv[sys.argv.index("--tools") + 1].split(",")):
            return True
        for entry in json.loads(Path(root, "hooks", "hooks.json").read_text())["hooks"]["PreToolUse"]:
            for hook in entry["hooks"] if re.fullmatch(entry["matcher"], tool) else []:
                if subprocess.run(hook["command"], shell=True, input=json.dumps({"tool_name": tool, "tool_input": given}), text=True, capture_output=True, env={**os.environ, "CLAUDE_PLUGIN_ROOT": root}).returncode == 2:
                    return True
        return False
    EDIT = "Edit"
    def over_budget(label):
        print(json.dumps({"result": "", "is_error": True, "subtype": "error_max_budget_usd", "total_cost_usd": 9, "num_turns": 3, "duration_ms": 60000, "session_id": f"id-{label}"}))
        sys.exit(1)
    def full(label):
        print(json.dumps({"result": "You've hit your session limit · resets 3pm", "is_error": True, "subtype": "success", "total_cost_usd": 0.1, "num_turns": 1, "duration_ms": 1000, "session_id": f"id-{label}"}))
        sys.exit(1)
role = "" if os.environ.get("FAKE_PLAIN") else os.environ.get("IRS_ROLE")  # FAKE_PLAIN: each role is an agent with an `out:` file
if role == "planner":
    git("checkout", "-q", "-b", "t-1-x")
    Path("IMPLEMENTME.md").write_text((tmp / "plan-of-the-item.md").read_text())
    print(json.dumps({"result": "ok", "total_cost_usd": 0.5}))
    sys.exit()
if resumed:
    label = sys.argv[sys.argv.index("--resume") + 1].removeprefix("id-")
elif role == "learn":
    label = "learn"
elif "=== CHANGE DATA" in prompt:
    label = "security-1"
else:
    label = re.search(r"(?m)^out: \S*/([\w-]+)\.json$", prompt).group(1)
common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir"))
state = sorted(common.glob("shipit/**/state.json"), key=lambda p: p.stat().st_mtime)[-1]
with (tmp / "calls.jsonl").open("a") as f:
    f.write(json.dumps({"label": label, "resumed": resumed, "role": os.environ.get("IRS_ROLE"), "args": sys.argv[1:], "prompt": prompt, "program": ME, "env": {k: v for k, v in os.environ.items() if k.startswith(("IRS_", "GIT_CONFIG"))}}) + "\n")
cfg = json.loads((tmp / "cfg.json").read_text()).get(label, {})
cfg = {**cfg, **cfg.get(ME, {})}  # {"codex": {...}}: what only the agent of one program does
tried = {command: blocked("Bash", {"command": command}) for command in cfg.get("tries", [])}
if "edit" in cfg:
    tried["edit tool"] = blocked(EDIT, {"file_path": cfg["edit"], "command": "*** Add File: " + cfg["edit"]})
    if not tried["edit tool"]:
        Path(cfg["edit"]).write_text("edited\n")
if "script" in cfg:  # a command in a script: no hook reads it
    tried["script"] = subprocess.run(cfg["script"], shell=True, capture_output=True).returncode != 0
if tried and not resumed:
    with (tmp / "tried.jsonl").open("a") as f:
        f.write(json.dumps({"label": label, **tried}) + "\n")
if label == "learn":
    Path(re.search(r"(?m)^out: (\S+)$", prompt).group(1)).write_text("## Learn\n### pytest\nA tool.\n")
for key in ("files", "dirty"):
    for name, text in (cfg.get(key) or {}).items() if not resumed else []:
        if text is None:
            Path(name).unlink()
        else:
            Path(name).parent.mkdir(parents=True, exist_ok=True)
            Path(name).write_text(text)
        if key == "files":
            git("add", "-A", name)
if cfg.get("files") and not resumed:
    git("commit", "-q", "-m", label)
(tmp / f"at-{label}").touch()
if ME in cfg.get("full", []) or resumed and ME in cfg.get("full_resume", []):  # the plan of the owner has no usage left
    full(label)
if cfg.get("over_budget"):
    over_budget(label)
time.sleep(cfg.get("sleep", 0))
if cfg.get("fail"):
    sys.exit("usage limit")
answer = cfg.get("resumed") if resumed else cfg.get("answer", {"status": "done"} if label.startswith("impl") else {"verdict": "clean"})
if label == "security-1":
    reply = json.dumps(cfg.get("answer", {"findings": []})) if cfg.get("answer", {}) is not None else "no JSON"
    print(json.dumps({"type": "result", "result": reply, "total_cost_usd": 0.25, "num_turns": 3, "duration_ms": 60000, "session_id": "id-security-1"}))
    sys.exit()
if answer is not None and label != "learn":
    (state.parent / f"{label}.json").write_text(json.dumps(answer).replace("$R", str(state.parent)))
print(json.dumps({"result": "ok", "total_cost_usd": 1, "num_turns": 3, "duration_ms": 60000, "session_id": f"id-{label}"}))
'''

# The answer of a fake Codex to `hooks/list` of provider_codex_hook.py: the hook of the start options, trusted only with its hash. UNTRUSTED: a Codex that does not accept it.
HOOKS_LIST = r'''
def hooks_list():
    known = any(a.startswith("hooks.state=") and "sha256:ours" in a for a in sys.argv) and not os.environ.get("UNTRUSTED")
    rows = [{"key": "flags:0", "source": "sessionFlags", "currentHash": "sha256:ours", "trustStatus": "trusted" if known else "untrusted", "enabled": True}] if any(a.startswith("hooks.PreToolUse=") for a in sys.argv) else []
    return {"data": [{"hooks": [{"key": "owner:0", "source": "user", "currentHash": "sha256:other", "trustStatus": "untrusted", "enabled": True}, *rows]}]}
if sys.argv[1:2] == ["app-server"]:
    for line in sys.stdin:
        if json.loads(line).get("method") == "hooks/list":
            print(json.dumps({"id": 2, "result": hooks_list()}), flush=True)
    sys.exit()
'''

# The same agent in the form of the other program: `resume <id>` as words, and one event per line.
FAKE_CODEX = (FAKE_CLAUDE.replace('"--resume"', '"resume"').replace("print(json.dumps(", "say((")
              .replace("tmp, prompt = ", HOOKS_LIST + """
ME, EDIT = "codex", "apply_patch"
def setting(key):
    text = next(a.split("=", 1)[1] for a in sys.argv if a.startswith(key + "="))
    return json.loads(re.sub(r'("(?:[^"\\\\]|\\\\.)*")=', r"\\1:", text))
def blocked(tool, given):
    for entry in setting("hooks.PreToolUse"):
        for hook in entry["hooks"] if re.fullmatch(entry["matcher"], tool) else []:
            if subprocess.run(hook["command"], shell=True, input=json.dumps({"tool_name": tool, "tool_input": given}), text=True, capture_output=True).returncode == 2:
                return True
    return False
def started(label, tokens):
    folder = Path.home() / ".codex" / "sessions" / "2026" / "12" / "28"
    folder.mkdir(parents=True, exist_ok=True)
    print(json.dumps({"type": "thread.started", "thread_id": f"id-{label}"}), flush=True)
    (folder / f"rollout-2026-12-28T00-00-00-id-{label}.jsonl").write_text(json.dumps({"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": tokens}}}) + "\\n")
def over_budget(label):
    started(label, {"input_tokens": 50_000_000, "cached_input_tokens": 0, "output_tokens": 0})
    time.sleep(60)
def full(label):
    if cfg.get("no_tokens"):  # the limit stops the session before its first model call, so it has no token count
        print(json.dumps({"type": "thread.started", "thread_id": f"id-{label}"}), flush=True)
    else:
        started(label, {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 0})
    for kind in ("error", "turn.failed"):
        print(json.dumps({"type": kind, "message": "You've hit your usage limit. Try again at 3:15 PM.", "error": {"message": "You've hit your usage limit. Try again at 3:15 PM."}}))
    sys.exit(1)
def say(reply):
    known = json.loads((tmp / "cfg.json").read_text())
    print(json.dumps({"type": "thread.started", "thread_id": reply.get("session_id", "id-plan")}))
    print(json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": "true"}}))
    print(json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": reply["result"]}}))
    print(json.dumps({"type": "turn.completed", "usage": known.get("tokens", {"input_tokens": 1000, "cached_input_tokens": 400, "output_tokens": 100})}))
tmp, prompt = """))
FAKES = {"claude": FAKE_CLAUDE, "codex": FAKE_CODEX}  # one fake for each provider of rules/providers.json. A new provider needs one here: tests/test_providers.py then tests it
NO_PROGRAM = '#!/bin/sh\ntouch "$FAKE/$(basename "$0")-ran"\nexit 1\n'  # in place of a program that this Mac does not have: a test sees when something starts it

FAKE_GH = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
tmp, a = Path(os.environ["FAKE"]), sys.argv[1:]
file = tmp / "gh.json"
db = json.loads(file.read_text())
with (tmp / "gh.jsonl").open("a") as f:
    f.write(json.dumps(a) + "\n")
opt = lambda name: a[a.index(name) + 1] if name in a else None
head = lambda p: subprocess.run(["git", "rev-parse", "-q", "--verify", p["headRefName"]], cwd=tmp / "app.git", capture_output=True, text=True).stdout.strip() or p.get("headRefOid", "")
for fail in db.get("fail", []):
    if a[: len(fail)] == fail or (fail[0] in a and len(fail) == 1):
        sys.exit("HTTP 502")
if a[:2] == ["repo", "view"]:
    print("me/app")
elif a[:2] == ["issue", "list"]:
    print(json.dumps(db["issues"]))
elif a[:2] == ["issue", "create"]:
    db["issues"].append({"number": 7 + len(db["issues"]), "title": opt("--title"), "body": Path(opt("--body-file")).read_text()})
    print(f"https://github.com/me/app/issues/{db['issues'][-1]['number']}")
elif a[:2] == ["issue", "view"]:
    print("# T-1: Add x\n\n## Done when\n- it works\n")
elif a[:2] == ["pr", "list"]:
    print(json.dumps([{**p, "headRefOid": head(p)} for p in db["prs"] if opt("--head") in (None, p["headRefName"])]))
elif a[:2] == ["pr", "create"]:
    if "--draft" in a and db.get("no_drafts"):
        sys.exit("GraphQL: Draft pull requests are not supported in this repository. (createPullRequest)")
    db["prs"].append({"number": 20, "url": "https://github.com/me/app/pull/20", "headRefName": opt("--head"), "title": opt("--title"), "body": Path(opt("--body-file")).read_text(), "state": "OPEN", "files": [{"path": "src/a.py"}], "isDraft": "--draft" in a,
                      "headRefOid": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()})
    print(db["prs"][-1]["url"])
elif a[:2] == ["pr", "edit"]:
    db["prs"][0]["body"] = Path(opt("--body-file")).read_text()
elif a[:2] == ["pr", "view"]:
    p = db["prs"][0]
    said = {"pass": "SUCCESS", "fail": "FAILURE", "pending": ""}[db.get("ci", "pass")]
    print(json.dumps({"isDraft": False, **p, "headRefOid": head(p), "reviews": db.get("reviews", []), "baseRefName": "main", "mergeStateStatus": "CLEAN", "labels": [], "comments": [], "statusCheckRollup": [{"conclusion": said}]}))
elif a[:2] == ["pr", "ready"]:
    p = db["prs"][0]
    p["isDraft"] = "--undo" in a
    db.setdefault("drafted", []).append([p["isDraft"], head(p)])  # with the commit that GitHub had then
elif a[:2] == ["pr", "checkout"]:
    subprocess.run(["git", "checkout", "-q", db["prs"][0]["headRefName"]], check=True)
elif a[:2] == ["pr", "comment"]:
    db.setdefault("comments", []).append(opt("--body"))
elif a[:2] == ["pr", "checks"]:
    print(json.dumps([{"name": "ci", "bucket": db.get("ci", "pass"), "link": "https://ci"}]))
elif a[:2] == ["api", "graphql"] and "reviewThreads" in " ".join(a):
    print(json.dumps({"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": db.get("threads", [])}}}}}))
elif a[:2] == ["api", "graphql"]:
    db.setdefault("replies", []).append([x.split("=", 1)[1] for x in a if x.startswith(("thread=", "body="))])
file.write_text(json.dumps(db))
'''

PLAN = "### Chunk 1: A | status: ready\n- [ ] T-1: Add x | done: it works (after: none)\n\n- [ ] T-2: Add y (after: T-1)\n"
IMPLEMENTME = """# T-1: Add x
chunk: 1 | test_cmd: `true` | implementme: 1.30.0
issue: none

> - [ ] T-1: Add x | done: it works (after: none)

purpose: The user gets x.

## Change
It adds x.

## Done when
- Given a, when b, then c.

## Files
- touch: `src/a.py` (new): x

## Questions
- none
"""
PROOF = {"item": "Done when 1: c", "kind": "run", "did": "I ran a.", "command": "python3 src/a.py", "output": "x", "fails_without": "pytest -> 1 failed"}
CODE = {"files": {"src/a.py": "x\n"}, "answer": {"version": "1.21.0", "status": "done", "summary": "The app now has x."}}
SHORT = {"real_run": {"did": "I ran a.", "command": "python3 src/a.py", "output": "x"}, "before_you_merge": ["Nothing is deleted."]}
CLEAN = {"answer": {"version": "1.24.0", "verdict": "clean", "proof": [PROOF], **SHORT}}
BUG = {"id": "F-1", "type": "bug", "where": "src/a.py:1", "problem": "x is | wrong", "rule": "Done when 1", "evidence": "e"}
DOCS = {"id": "F-1", "type": "docs", "where": "README.md:3", "problem": "a wrong command", "rule": "false text", "evidence": "e"}


def found(*findings, **more):
    return {"answer": {"version": "1.24.0", "verdict": "findings", "findings": list(findings), **more}}


class World:
    def __init__(self, tmp, cfg, branch="t-1-x", provider=None, usage=None):
        """provider: the one that the owner chose. Then the Mac has only the program of that one. None or `auto`: it has each program, and shipit chooses.
        usage: {provider: percent of its limit, or None for not signed in}. The home folder always has a usage file, so no test starts a program to read the usage."""
        self.tmp, self.app = tmp, tmp / "app"
        self.env = {**{k: v for k, v in os.environ.items() if k != "IRS_PROVIDER"}, "PATH": f"{tmp / 'bin'}:{os.environ['PATH']}", "HOME": str(tmp), "FAKE": str(tmp),
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        (tmp / "bin").mkdir()
        if provider:
            (tmp / ".config" / "shipit").mkdir(parents=True)
            (tmp / ".config" / "shipit" / "provider").write_text(provider + "\n")
        self.usage(usage or {})
        programs = {name: FAKES[name] if provider in (None, "auto", name) else NO_PROGRAM for name in json.loads((SHIPIT.parents[1] / "rules" / "providers.json").read_text())["providers"]}
        for name, text in (*programs.items(), ("gh", FAKE_GH), ("caffeinate", "#!/bin/sh\n")):
            (tmp / "bin" / name).write_text(text)
            (tmp / "bin" / name).chmod(0o755)
        self.git("init", "-q", "--bare", "-b", "main", "app.git", cwd=tmp)
        self.git("clone", "-q", "app.git", "app", cwd=tmp)
        self.git("checkout", "-q", "-B", "main")
        (self.app / "plan.md").write_text(PLAN)
        (self.app / "README.md").write_text("read\n")
        (self.app / ".github" / "workflows").mkdir(parents=True)
        (self.app / ".github" / "workflows" / "ci.yml").write_text("on: pull_request\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "start")
        self.git("push", "-q", "-u", "origin", "main")
        self.start = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-b", branch)
        (self.app / "IMPLEMENTME.md").write_text(IMPLEMENTME)
        self.cfg(cfg)
        self.gh(issues=[], prs=[])
        self.R = self.app / ".git" / "shipit" / "T-1"

    def git(self, *args, cwd=None, check=True):
        return subprocess.run(["git", *args], cwd=cwd or self.app, env=self.env, check=check, capture_output=True, text=True).stdout.strip()

    def usage(self, percents):
        """What shipit knows about the plans, so it starts no program to read them. A provider that is not named is signed in, with 10 percent."""
        names = json.loads((SHIPIT.parents[1] / "rules" / "providers.json").read_text())["providers"]
        file = self.tmp / ".config" / "shipit" / "usage.json"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({n: {"at": 4102444800, "ready": percents.get(n, 10) is not None, "limits": [{"name": "Limit", "percent": percents.get(n, 10)}], "full_until": 0} for n in names}))

    def cfg(self, cfg):
        (self.tmp / "cfg.json").write_text(json.dumps(cfg))

    def gh(self, **change):
        """Change what GitHub has. Return all of it."""
        path = self.tmp / "gh.json"
        db = {**(json.loads(path.read_text()) if path.exists() else {}), **change}
        path.write_text(json.dumps(db))
        return db

    def start_build(self, *args, patch=""):
        """patch: Python that runs in the process of the build before it starts, for example a price."""
        program = [str(SHIPIT / "build.py")] if not patch else ["-c", f"import runpy, sys; sys.path.insert(0, {str(SHIPIT)!r}); sys.argv = sys.argv[1:]\n{patch}\nrunpy.run_path(sys.argv[0], run_name='__main__')", str(SHIPIT / "build.py")]
        return subprocess.Popen([sys.executable, *program, *args], cwd=self.app, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def build(self, *args, run_dir=None, patch=""):
        """Run build.py. Return result.json, or {} when nothing ran. `self.out` has what the owner sees."""
        p = self.start_build(*args, patch=patch)
        self.out, err = p.communicate(timeout=60)
        assert not err, err
        path = (run_dir or self.R) / "result.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def tried(self):
        """What each agent tried against its limits: {label: {command: True when it was blocked}}."""
        path = self.tmp / "tried.jsonl"
        return {row.pop("label"): row for row in map(json.loads, path.read_text().splitlines())} if path.exists() else {}

    def all_calls(self):
        path = self.tmp / "calls.jsonl"
        return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []

    def calls(self):
        return [c for c in self.all_calls() if c["label"] != "security-1"]

    def security_calls(self):
        return [c for c in self.all_calls() if c["label"] == "security-1"]

    def labels(self):
        return [c["label"] + ("+" if c["resumed"] else "") for c in self.calls()]

    def gh_calls(self, *start):
        return [a for a in map(json.loads, (self.tmp / "gh.jsonl").read_text().splitlines()) if a[: len(start)] == list(start)]

    def pr(self):
        return self.gh()["prs"][0] if self.gh()["prs"] else None
