"""Free tests: the start command and the environment that each mode gets from its contract. Run: uv run --with pytest pytest tests/test_contracts.py"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "shipit"))
import contracts  # noqa: E402
import providers  # noqa: E402
from contracts import MODES, claude_args, rules_text, session_env  # noqa: E402

HEADLESS = [m for m, c in MODES.items() if c["start"] == "headless"]
TYPED = [m for m, c in MODES.items() if c["start"] == "typed"]
CHROME = ["home-lead", "home-chat", "home-work"]


def option(args, name):
    return args[args.index(name) + 1] if name in args else None


@pytest.mark.parametrize("mode", MODES)
def test_a_session_gets_the_tools_and_the_model_of_its_contract_and_no_server(mode):
    args = claude_args(mode)
    chrome = mode in CHROME  # these chats work in a tab of the owner's Chrome, and ToolSearch loads its tools only when needed
    assert option(args, "--tools").split(",") == MODES[mode]["tools"] + ["ToolSearch"] * chrome and option(args, "--model") == ("level" in MODES[mode] and providers.model(MODES[mode]["level"], "claude") or None)
    assert "--strict-mcp-config" in args and option(args, "--mcp-config") == '{"mcpServers":{}}'
    assert ("--chrome" in args, "--no-chrome" in args) == (chrome, not chrome)


def test_the_owner_can_choose_another_model_for_a_session():
    assert claude_args("home-lead", model="sonnet").count("--model") == 1 and option(claude_args("home-lead", model="sonnet"), "--model") == "sonnet"


@pytest.mark.parametrize("mode", HEADLESS)
def test_a_headless_session_has_limits_and_loads_no_instruction_file(mode):
    args = claude_args(mode, "/r.md")
    assert float(option(args, "--max-budget-usd")) == MODES[mode]["budget_usd"]
    assert json.loads(option(args, "--settings")) == {"claudeMdExcludes": [contracts.USER_FILE, contracts.USER_RULES, "**/CLAUDE.md", "**/AGENTS.md"]}
    assert option(args, "--system-prompt-file" if MODES[mode]["rules"] == "replace" else "--append-system-prompt-file") == "/r.md"
    assert int(session_env(mode)["CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"]) >= 3600000


@pytest.mark.parametrize("mode", TYPED)
def test_a_typed_session_keeps_the_instruction_files_and_only_a_work_chat_cannot_push(mode):
    assert "--settings" not in claude_args(mode) and "--max-budget-usd" not in claude_args(mode)
    assert bool({k for k in session_env(mode) if k.startswith("GIT_CONFIG") and k not in contracts.os.environ}) == (mode == "home-work")


def test_grill_and_architecture_have_no_web_tools():
    assert {m for m, c in MODES.items() if {"WebSearch", "WebFetch"} & set(c["tools"])} == {"research", "research-agent", "quick-talk", "owner-guide"}


def test_an_added_text_comes_after_the_rules_and_an_unknown_one_is_an_error():
    text = rules_text("reviewer-round1", ["reviewer-ui"])
    assert text.startswith(rules_text("reviewer-round1")) and len(text) > len(rules_text("reviewer-round1"))
    with pytest.raises(ValueError):
        rules_text("reviewer-round1", ["planner-learn"])


@pytest.mark.parametrize("role", sorted({MODES[m]["role"] for m in HEADLESS}))
def test_git_push_fails_in_a_headless_session(role, tmp_path):
    mode = next(m for m in HEADLESS if MODES[m]["role"] == role)
    env = {**session_env(mode), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    git = lambda *a, cwd=tmp_path / "app": subprocess.run(["git", *a], cwd=cwd, env=env, capture_output=True, text=True)  # noqa: E731
    git("init", "-q", "--bare", "app.git", cwd=tmp_path)
    git("clone", "-q", "app.git", "app", cwd=tmp_path)
    git("commit", "-q", "--allow-empty", "-m", "a")
    assert env["IRS_ROLE"] == role and git("push", "origin", "HEAD").returncode and not git("for-each-ref", cwd=tmp_path / "app.git").stdout
    assert git("fetch", "origin").returncode == 0
