"""Free unit tests for skills/shipit/roles.py. Run: uv run --with pytest pytest tests/test_roles.py"""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "shipit"))
import roles  # noqa: E402


def agent_tools(name):
    text = (ROOT / "agents" / f"{name}.md").read_text()
    return set(re.search(r"^tools: (.*)$", text, re.M).group(1).split(", "))


@pytest.mark.parametrize("agent", ["implementer", "reviewer"])
def test_an_agent_gets_the_tools_of_its_agent_file(agent):
    assert agent_tools(agent) == set(roles.TOOLS[agent])


@pytest.mark.parametrize("agent", ["implementer", "reviewer"])
def test_agents_do_not_load_instruction_files(agent):
    args = roles.claude_args(agent)
    assert json.loads(args[args.index("--settings") + 1]) == {"claudeMdExcludes": [roles.USER_FILE, roles.USER_RULES, "**/CLAUDE.md", "**/AGENTS.md"]}


def test_wave_sessions_cannot_ask_the_user():
    assert "AskUserQuestion" not in roles.TOOLS["wave-implementme"]


def test_wave_implementme_keeps_the_project_files():
    args = roles.claude_args("wave-implementme")
    assert json.loads(args[args.index("--settings") + 1]) == {"claudeMdExcludes": [roles.USER_FILE, roles.USER_RULES]}


def test_typed_role_keeps_every_instruction_file():
    assert "--settings" not in roles.claude_args("grill")


@pytest.mark.parametrize("role", ["implementer", "reviewer", "wave-implementme"])
def test_a_headless_session_waits_longer_than_10_minutes_for_a_subagent(role):
    assert int(roles.session_env(role)["CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"]) >= 3600000


@pytest.mark.parametrize("role", [r for r in roles.TOOLS if r.startswith("wave-") or r in roles.AGENTS])
def test_git_push_fails_in_a_headless_session(role, tmp_path):
    env = {**roles.session_env(role), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    git = lambda *a, cwd=tmp_path / "app": subprocess.run(["git", *a], cwd=cwd, env=env, capture_output=True, text=True)  # noqa: E731
    git("init", "-q", "--bare", "app.git", cwd=tmp_path)
    git("clone", "-q", "app.git", "app", cwd=tmp_path)
    git("commit", "-q", "--allow-empty", "-m", "a")
    assert git("push", "origin", "HEAD").returncode and not git("for-each-ref", cwd=tmp_path / "app.git").stdout
    assert git("fetch", "origin").returncode == 0


def test_a_typed_session_can_push():
    assert "GIT_CONFIG_COUNT" not in {k for k in roles.session_env("grill") if k not in roles.os.environ}


def test_launcher_puts_the_prompt_before_the_options(monkeypatch):
    calls = []
    monkeypatch.setattr(roles, "update_plugin", lambda: None)  # never update the real plugin in a test
    monkeypatch.setattr(roles.os, "execvpe", lambda name, args, env: calls.append((args, env)))
    monkeypatch.setattr(sys, "argv", ["roles.py", "grill", "chunk", "3"])
    roles.main()
    args, env = calls[0]
    assert args[:2] == ["claude", "/irs:grill chunk 3"]
    assert env["IRS_ROLE"] == "grill"


def test_launcher_refuses_a_wave_role(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["roles.py", "wave-implementme"])
    with pytest.raises(SystemExit):
        roles.main()


def test_the_start_command_is_short_only_when_our_command_is_on_the_mac(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert re.fullmatch(r"cd '/my app' && python3 \S+/roles.py shipit 12", roles.start_command("/my app", "shipit", "12"))
    for name in ("shipit", "irs"):
        (tmp_path / name).write_text("#!/bin/sh\nanother program\n")
        (tmp_path / name).chmod(0o755)
    assert "roles.py" in roles.start_command("/a", "shipit") and "roles.py" in roles.start_command("/a", "grill")
    for name in ("shipit", "irs"):
        (tmp_path / name).write_text("#!/bin/sh\nexec python3 ~/.claude/plugins/marketplaces/irskills/skills/shipit/roles.py\n")
    assert roles.start_command("/my app", "shipit", "12") == "cd '/my app' && shipit 12"
    assert roles.start_command("/a", "grill", "chunk 3") == "cd /a && irs grill 'chunk 3'"
