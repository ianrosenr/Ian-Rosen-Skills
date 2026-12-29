"""How shipit starts OpenAI Codex. Only this file knows the program `codex`, its options, its sandbox and its session files.

docs/providers.md has the table of the limits, and says which ones are not equal to the limits of the other providers.
Facts of `codex exec` that this file uses (codex-cli 0.166.0, its --help and learn.chatgpt.com/docs):
- `--json` prints one event per line. `thread.started` has the id of the session. `turn.completed` has the tokens.
- No option limits the cost. Codex writes the tokens of each model call in its own session file, so a thread here reads that file and stops the session.
- A hook `PreToolUse` gets the same input as hooks/agent_guard.py reads, and exit code 2 blocks the command.
- The sandbox makes the git folder read-only. A permission profile gives it back, so an agent can commit.
"""

import json
import os
import shlex
import signal
import subprocess
import sys
import threading
import time
from contextlib import suppress
from pathlib import Path

import providers
from contracts import MODES, ROOT

NAME = "codex"
MARK = "permissions.shipit"  # each headless session has this option
POLL = 5  # seconds between two looks at the cost of a session
CHANGES, WEB = {"Bash", "Edit", "Write"}, {"WebSearch", "WebFetch"}  # tools of a contract that need a sandbox with write access, and the web search of Codex
GUARD = f"{shlex.quote(sys.executable)} {shlex.quote(str(ROOT / 'hooks' / 'agent_guard.py'))}"
# A headless session loads no plugin, no app and no instruction file: its prompt holds the project rules that it needs.
ALONE = {"approval_policy": "never", "project_doc_max_bytes": 0, "features.plugins": False, "features.apps": False, "features.memories": False, "skills.include_instructions": False,
         "hooks.PreToolUse": [{"matcher": "^Bash$", "hooks": [{"type": "command", "command": GUARD, "timeout": 10}]}]}


def env(mode):
    """What the environment of a session gets for this program."""
    return {}


def toml(value):
    """A value in the form that `codex -c key=value` reads."""
    if isinstance(value, dict):
        return "{" + ",".join(f"{json.dumps(k, ensure_ascii=False)}={toml(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(toml(v) for v in value) + "]"
    return json.dumps(value, ensure_ascii=False)


def config(values):
    return [x for key, value in values.items() for x in ("-c", f"{key}={toml(value)}")]


def git_folders(wt):
    """(the folders of git that a commit in `wt` writes, the folders that Codex can take for the project). Codex makes the git folder read-only without them."""
    r = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir", "--absolute-git-dir", "--show-toplevel"], cwd=wt, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if r.returncode:
        return [], [os.path.realpath(wt)]
    common, own, top = (os.path.realpath(x) for x in r.stdout.splitlines())
    return list(dict.fromkeys([common, own])), list(dict.fromkeys([top, os.path.dirname(common), os.path.realpath(wt)]))


def limits(mode, wt, more=(), owner=False):
    """The sandbox and the web search of a mode, from the tools of its contract. more: other folders that the session can write. owner: the owner is there, and decides if Codex trusts the folder."""
    tools = set(MODES[mode]["tools"])
    writes, projects = git_folders(wt)
    extra = [str(Path(f).expanduser()) for f in providers.PROVIDERS[NAME].get("writable", [])]
    folders = [f for f in dict.fromkeys([*writes, *(os.path.realpath(m) for m in more if m), *extra]) if os.path.isdir(f)]
    if tools & CHANGES:  # the network: tests install packages, and `gh` reads GitHub. hooks/agent_guard.py and the push address stop a push
        profile = {"extends": ":workspace", "filesystem": {f: "write" for f in folders}, "network": {"enabled": True}}
    else:
        profile = {"extends": ":read-only", "network": {"enabled": False}}
    # without `projects`, Codex writes the folder as trusted in the config file of the owner, and then loads the config and the hooks of the repo
    return config({"default_permissions": "shipit", "permissions.shipit": profile, "web_search": "live" if tools & WEB else "disabled",
                   **({} if owner else {"projects": {p: {"trust_level": "untrusted"} for p in projects}})})


def model_of(mode, model=""):
    return model or providers.model(MODES[mode]["level"], NAME)


def session_files():
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"


def spent(session):
    """The tokens of a session up to now, from the file that Codex keeps of it: {input_tokens, cached_input_tokens, output_tokens}. {} when there is none."""
    files = sorted(session_files().glob(f"*/*/*/rollout-*{session}.jsonl")) if session else []
    if not files:
        return {}
    with files[-1].open("rb") as f:
        f.seek(max(f.seek(0, os.SEEK_END) - 200_000, 0))
        rows = [row for row in f.read().decode(errors="replace").splitlines() if '"token_count"' in row]
    for row in reversed(rows):
        with suppress(ValueError, AttributeError, TypeError):
            if total := json.loads(row)["payload"]["info"]["total_token_usage"]:
                return total
    return {}


def billed(usage, before=None):
    """{input, cached, output} tokens as the price table counts them. Codex counts the cached tokens also as input tokens. before: the tokens of the session before this prompt."""
    new = {k: (usage.get(k) or 0) - ((before or {}).get(k) or 0) for k in ("input_tokens", "cached_input_tokens", "output_tokens")}
    return {"input": max(new["input_tokens"] - new["cached_input_tokens"], 0), "cached": max(new["cached_input_tokens"], 0), "output": max(new["output_tokens"], 0)}


def events_of(file):
    rows = []
    for row in file.read_text().splitlines() if file.exists() else []:
        with suppress(ValueError):
            if isinstance(event := json.loads(row), dict):
                rows.append(event)
    return rows


class Watch:
    """Stops a session when its cost reaches the limit of its contract. Codex has no option for this limit."""

    def __init__(self, events, model, budget, before):
        self.events, self.model, self.budget, self.before, self.over = events, model, budget, before, False

    def session(self):
        return next((e.get("thread_id") for e in events_of(self.events) if e.get("type") == "thread.started"), None)

    def start(self, process):
        threading.Thread(target=self.run, args=(process,), daemon=True).start()

    def run(self, process):
        while process.poll() is None:
            cost = providers.usd(NAME, self.model, billed(spent(self.session()), self.before))
            if cost is not None and cost >= self.budget:
                self.over = True
                for sign in (signal.SIGTERM, signal.SIGKILL):  # the session has its own process group
                    with suppress(OSError):
                        os.killpg(process.pid, sign)
                    end = time.monotonic() + 10
                    while process.poll() is None and time.monotonic() < end:
                        time.sleep(0.2)
                return
            time.sleep(POLL)


def headless(run, mode, rules, wt, env, limit, prompt, out, add_dir=None, resume=None):
    """One headless session. run: sessions.session. Save its JSON in `out`. Return (ok, its whole last reply, its stats, True when it reached its cost limit)."""
    c, model, events = MODES[mode], model_of(mode), out.with_name(f"{out.stem}-events.jsonl")
    how = {"model_instructions_file": str(rules)} if c["rules"] == "replace" else {"developer_instructions": Path(rules).read_text()}
    before = spent(resume) if resume else {}
    priced = providers.usd(NAME, model, {}) is not None
    watch = Watch(events, model, c["budget_usd"], before)
    started = time.monotonic()
    with events.open("w") as f:
        # the options come before `resume`: it does not take all of them after it
        _, stderr, ended_well = run(["codex", "exec", "--json", "--ignore-user-config", "--ignore-rules", "--dangerously-bypass-hook-trust", "-m", model,
                                     *limits(mode, wt, [add_dir, env.get("TMPDIR")]), *config({**ALONE, **how}), *(["resume", resume] if resume else []), "-"],
                                    wt, env, limit, prompt, stdout=f, started=watch.start if priced else None)
    rows = events_of(events)
    session = next((e.get("thread_id") for e in rows if e.get("type") == "thread.started"), None) or resume
    items = [e.get("item") or {} for e in rows if e.get("type") == "item.completed"]
    said = next((str(i.get("text") or "") for i in reversed(items) if i.get("type") == "agent_message"), "")
    done = next((e for e in reversed(rows) if e.get("type") == "turn.completed"), None)
    problem = next((str((e.get("error") or {}).get("message") or e.get("message") or "") for e in reversed(rows) if e.get("type") in ("turn.failed", "error")), "")
    kept = spent(session)  # it also counts a session that was stopped, and it counts a resumed session from its start
    usage = kept or (done or {}).get("usage") or {}
    tokens = billed(usage, before if kept else None)
    cost = providers.usd(NAME, model, tokens) if usage else None
    ok = bool(ended_well and done and not watch.over)
    stats = {"calls": 1 + sum(i.get("type") not in ("agent_message", "reasoning", "error") for i in items), "minutes": round((time.monotonic() - started) / 60, 1), "tokens": tokens,
             **({"usd": round(cost, 2)} if cost is not None else {"no_price": model})}
    if not rows:  # Codex did not start
        out.write_text(stderr)
        return False, stderr, {}, False
    out.write_text(json.dumps({"provider": NAME, "session_id": session, "result": said, "is_error": not ok, "model": model, "usage": tokens, "num_turns": stats["calls"],
                               "duration_ms": round((time.monotonic() - started) * 1000), **({"total_cost_usd": cost} if cost is not None else {}), "error": problem or (stderr[-2000:] if not ok else ""),
                               "events": str(events)}))
    return ok, said if ok else problem or stderr or said, stats, watch.over


def typed(mode, prompt, rules_file):
    """The command that starts the session of a typed skill. The owner is there, so Codex asks the owner before it leaves the sandbox."""
    return ["codex", "-m", model_of(mode), "-a", "on-request", *limits(mode, Path.cwd(), owner=True), *config({"developer_instructions": Path(rules_file).read_text()}), prompt]


def transcript(session):
    """None: cost.py reads only the form of another program."""
    return None
