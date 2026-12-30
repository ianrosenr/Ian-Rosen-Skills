"""How shipit starts Claude Code. Only this file knows the program `claude`, its options, its plugin folder and its session files.

The measurements are in docs/token-management.md, "Context per role".
"""

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

import providers
from contracts import MODES, ROOT
from usage_read import answer

NAME = "claude"
MARK = "--max-budget-usd"  # each headless session has this option
LOADS_SKILLS, SKILL_PROMPT = True, "/irs:{role}"  # its plugin gives the text of a skill, and this prompt starts it
HOME = Path.home() / ".claude"
PLUGINS = HOME / "plugins"
SKILLS = PLUGINS / "marketplaces" / "irskills"  # Claude Code keeps a git clone of the skills here. Its name is fixed: the folder of the plugin has the version in its name
USER_FILE = str(HOME / "CLAUDE.md")
USER_RULES = str(HOME / "rules" / "**")
# Instruction files that a headless session does not load. Its prompt holds the project rules that it needs.
EXCLUDED_FILES = [USER_FILE, USER_RULES, "**/CLAUDE.md", "**/AGENTS.md"]
# Nobody talks to a headless session, so it does not load the notes about the user.
# `claude -p` stops a subagent that runs in the background after 10 minutes of waiting, and its work is lost. One hour instead.
HEADLESS_ENV = {
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS": "1",  # its rules say what it does with git
    "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "3600000",
    "FORCE_PROMPT_CACHING_5M": "1",  # docs/token-management.md
    "BASH_MAX_TIMEOUT_MS": "240000",  # a longer command goes on in the background, and the agent gets a call before its cache of 5 minutes ends
}
# What Claude Code says when the plan of the owner has no usage left. It is the result of a session that ended with an error. An epoch time can follow a `|`.
USAGE_LIMIT = re.compile(r"(?i)\b(?:usage|session|weekly|5-hour|opus|sonnet) limit\b|hit your [\w -]*limit|limit reached|out of extra usage")
USAGE_ARGS = ["-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]
SYSTEM_PROMPT = {"replace": "--system-prompt-file", "append": "--append-system-prompt-file"}


def env(mode):
    """What the environment of a session gets for this program."""
    return {"CLAUDE_CODE_AUTO_CONNECT_IDE": "false", **(HEADLESS_ENV if MODES[mode]["start"] == "headless" else {})}


def args(mode, rules_file=None, model=""):
    """The claude options of a mode. model: the owner chose another one than the contract has. Without the Skill tool, Claude Code also leaves out the skill list."""
    c = MODES[mode]
    chrome = c.get("chrome")  # a tab in the owner's Chrome. ToolSearch loads its browser tools only when needed (docs/token-management.md)
    args = ["--chrome" if chrome else "--no-chrome", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--tools", ",".join(c["tools"] + (["ToolSearch"] if chrome else []))]
    if model := model or ("level" in c and providers.model(c["level"], NAME)):
        args += ["--model", model]
    if rules_file:
        args += [SYSTEM_PROMPT[c["rules"]], str(rules_file)]
    if c["start"] == "headless":
        args += ["--max-budget-usd", str(c["budget_usd"]), "--settings", json.dumps({"claudeMdExcludes": EXCLUDED_FILES})]
    return args


def stats(reply):
    """Cost, calls, minutes and cache lifetime of one headless session, from its JSON output."""
    cache = (reply.get("usage") or {}).get("cache_creation") or {}
    m5, h1 = cache.get("ephemeral_5m_input_tokens", 0), cache.get("ephemeral_1h_input_tokens", 0)
    return {
        "usd": round(reply.get("total_cost_usd") or 0, 2),
        "calls": reply.get("num_turns"),
        "minutes": round((reply.get("duration_ms") or 0) / 60000, 1),
        "cache": "5m" if m5 and not h1 else "1h" if h1 and not m5 else "mixed" if m5 else "none",
    }


def headless(run, mode, model, rules, wt, env, limit, prompt, out, add_dir=None, resume=None):
    """One headless session. run: sessions.session. Save its JSON in `out`. Return (ok, its whole last reply, its stats, True when it reached its cost limit)."""
    stdout, stderr, ended_well = run(
        ["claude", "-p", "--plugin-dir", str(ROOT), "--permission-mode", "auto", "--output-format", "json", *args(mode, rules, model)]
        + (["--add-dir", str(add_dir)] if add_dir else []) + (["--resume", resume] if resume else []),
        wt, env, limit, prompt)
    try:
        reply = json.loads(stdout)
        said, numbers, ok, over = str(reply.get("result") or ""), stats(reply), ended_well and not reply.get("is_error"), reply.get("subtype") == "error_max_budget_usd"
        if not ok and not over and USAGE_LIMIT.search(said):
            numbers["full"] = limit_end(reply.get("session_id"), said)
        out.write_text(json.dumps({**reply, "provider": NAME}))
        return ok, said, numbers, over
    except (ValueError, TypeError, AttributeError):  # no JSON, or JSON of another form
        out.write_text(stdout or stderr)
        return False, stderr or stdout, {}, False


def limit_end(session, said=""):
    """When the usage limit that stopped a session starts again, in seconds. said: the error of the session. 0: Claude Code did not say it."""
    until = re.search(r"\|(\d{10})\b", said)
    return int(until[1]) if until else 0


def signed_in():
    r = subprocess.run(["claude", "auth", "status"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    return bool(json.loads(r.stdout).get("loggedIn"))


def usage(folder, ask=None):
    """The usage limits of the plan: [{name, percent, resets (seconds), model (only for a limit of one model)}]. The prompt `/usage` gives them with no model call.
    ask(options, messages, wanted): another way to start the program (the app has one).
    Claude Code answers it by itself, with `usage_report` (code.claude.com/docs/en/agent-sdk/typescript, SDKUsageReport). Only this field counts: when Claude Code gets no numbers, its text shows old ones with no mark."""
    prompt = {"type": "user", "message": {"role": "user", "content": "/usage"}, "parent_tool_use_id": None, "session_id": ""}
    ask = ask or (lambda options, messages, wanted: answer(["claude", *options], messages, folder, wanted))
    said = ask(USAGE_ARGS, [prompt], lambda m: m.get("type") == "result" or "usage_report" in m)
    return [{"name": limit_name(x), "percent": x.get("percent"), "resets": x.get("resets_at") and datetime.fromisoformat(x["resets_at"]).timestamp(),
             **({"model": m} if (m := ((x.get("scope") or {}).get("model") or {}).get("display_name")) else {})} for x in said["usage_report"]["rate_limits"]["limits"]]


def limit_name(x):
    """The names that `/usage` shows."""
    scope = x.get("scope") or {}
    of = (scope.get("model") or scope.get("surface") or {}).get("display_name")
    if x["kind"] == "session":
        return "Current session"
    if x["group"] == "weekly":
        return f"Current week ({of or 'all models'})" if of or x["kind"] == "weekly_all" else "Current week"
    return " ".join([x["kind"].replace("_", " ").capitalize(), *([f"({of})"] if of else [])])


def typed(mode, model, prompt, rules_file):
    """The command that starts the session of a typed skill. The prompt comes first: --mcp-config and --tools take all the words that follow them.
    rules_file: the rules of the mode, or None for a mode whose rules are its SKILL.md: the plugin gives that text."""
    return ["claude", prompt, *args(mode, rules_file, model)]


def update_skills(cwd=None):
    """Install the newest skills, then return their folder, or None. Claude Code updates only after a session loaded its skills.

    A project has its own installed version, so update both scopes. No network -> keep the installed version.
    """
    for words in (["marketplace", "update", "irskills"], ["update", "irs@irskills", "--scope", "user"], ["update", "irs@irskills", "--scope", "project"]):
        try:
            subprocess.run(["claude", "plugin", *words], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            return None
    r = subprocess.run(["git", "-C", str(SKILLS), "rev-parse", "HEAD"], capture_output=True, text=True)
    folder = PLUGINS / "cache" / "irskills" / "irs" / r.stdout.strip()[:12]
    return folder if r.stdout.strip() and (folder / "skills" / "shipit" / "ship.py").exists() else None


def transcript(session):
    """The file that Claude Code keeps of a session or of a helper agent, or None. cost.py reads its form."""
    root = HOME / "projects"
    found = sorted([*root.glob(f"**/agent-{session}.jsonl"), *root.glob(f"*/{session}.jsonl")], key=lambda p: p.stat().st_mtime)
    return found[-1] if found and re.fullmatch(r"[\w-]+", session) else None
