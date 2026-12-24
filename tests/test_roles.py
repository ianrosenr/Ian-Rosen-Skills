"""Free unit tests for skills/shipit/roles.py. Run: uv run --with pytest pytest tests/test_roles.py"""
import json
import re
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
    assert json.loads(args[args.index("--settings") + 1]) == {"claudeMdExcludes": [roles.USER_FILE, "**/CLAUDE.md", "**/AGENTS.md"]}


def test_wave_sessions_cannot_ask_the_user():
    assert "AskUserQuestion" not in roles.TOOLS["wave-implementme"]


def test_wave_implementme_keeps_the_project_files():
    args = roles.claude_args("wave-implementme")
    assert json.loads(args[args.index("--settings") + 1]) == {"claudeMdExcludes": [roles.USER_FILE]}


def test_typed_role_keeps_every_instruction_file():
    assert "--settings" not in roles.claude_args("grill")


@pytest.mark.parametrize("role", ["implementer", "reviewer", "wave-implementme"])
def test_a_headless_session_waits_longer_than_10_minutes_for_a_subagent(role):
    assert int(roles.session_env(role)["CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"]) >= 3600000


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
