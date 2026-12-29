"""How shipit starts Claude Code. Only this file knows the program `claude`, its options, its plugin folder and its session files.

The measurements are in docs/token-management.md, "Context per role".
"""

import json
import re
import subprocess
from pathlib import Path

import providers
from contracts import MODES, ROOT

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
}
SYSTEM_PROMPT = {"replace": "--system-prompt-file", "append": "--append-system-prompt-file"}


def env(mode):
    """What the environment of a session gets for this program."""
    return {"CLAUDE_CODE_AUTO_CONNECT_IDE": "false", **(HEADLESS_ENV if MODES[mode]["start"] == "headless" else {})}


def args(mode, rules_file=None, model=""):
    """The claude options of a mode. model: the owner chose another one than the contract has. Without the Skill tool, Claude Code also leaves out the skill list."""
    c = MODES[mode]
    args = ["--no-chrome", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--tools", ",".join(c["tools"])]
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


def headless(run, mode, rules, wt, env, limit, prompt, out, add_dir=None, resume=None):
    """One headless session. run: sessions.session. Save its JSON in `out`. Return (ok, its whole last reply, its stats, True when it reached its cost limit)."""
    stdout, stderr, ended_well = run(
        ["claude", "-p", "--plugin-dir", str(ROOT), "--permission-mode", "auto", "--output-format", "json", *args(mode, rules)]
        + (["--add-dir", str(add_dir)] if add_dir else []) + (["--resume", resume] if resume else []),
        wt, env, limit, prompt)
    try:
        reply = json.loads(stdout)
        said, numbers, ok, over = str(reply.get("result") or ""), stats(reply), ended_well and not reply.get("is_error"), reply.get("subtype") == "error_max_budget_usd"
        out.write_text(json.dumps({**reply, "provider": NAME}))
        return ok, said, numbers, over
    except (ValueError, TypeError, AttributeError):  # no JSON, or JSON of another form
        out.write_text(stdout or stderr)
        return False, stderr or stdout, {}, False


def typed(mode, prompt, rules_file):
    """The command that starts the session of a typed skill. The prompt comes first: --mcp-config and --tools take all the words that follow them.
    rules_file: the rules of the mode, or None for a mode whose rules are its SKILL.md: the plugin gives that text."""
    return ["claude", prompt, *args(mode, rules_file)]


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
