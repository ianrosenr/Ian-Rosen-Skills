"""Free unit tests for skills/shipit/roles.py. Run: uv run --with pytest pytest tests/test_roles.py"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "shipit"))
import roles  # noqa: E402


def test_launcher_puts_the_prompt_before_the_options(monkeypatch):
    calls = []
    monkeypatch.setenv("IRS_PROVIDER", "claude")
    monkeypatch.setattr(roles.providers, "missing", lambda provider=None: "")
    monkeypatch.setattr(roles, "update_plugin", lambda: None)  # never update the real plugin in a test
    monkeypatch.setattr(roles.os, "execvpe", lambda name, args, env: calls.append((args, env)))
    monkeypatch.setattr(sys, "argv", ["roles.py", "grill", "chunk", "3"])
    roles.main()
    args, env = calls[0]
    assert args[:2] == ["claude", "/irs:grill chunk 3"]
    assert env["IRS_ROLE"] == "grill"


def test_a_talk_gets_its_rules_and_its_input_in_a_file(monkeypatch):
    calls = []
    monkeypatch.setenv("IRS_PROVIDER", "claude")
    monkeypatch.setattr(roles.providers, "missing", lambda provider=None: "")
    monkeypatch.setattr(roles, "update_plugin", lambda: None)
    monkeypatch.setattr(roles.os, "execvpe", lambda name, args, env: calls.append((args, env)))
    monkeypatch.setattr(sys, "argv", ["roles.py", "retro", "chunk", "3"])
    roles.main()
    args, env = calls[0]
    text = Path(args[args.index("--append-system-prompt-file") + 1]).read_text()
    assert args[1] == "Start retro. chunk 3" and env["IRS_ROLE"] == "retro" and text.startswith(roles.rules_text("retro")) and "\n# Input\nskills: " in text


def test_launcher_refuses_a_wave_role(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["roles.py", "planner-wave"])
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
