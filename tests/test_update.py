"""Free unit tests for the plugin update. Run: uv run --with pytest pytest tests/test_update.py"""
import subprocess
import sys
from pathlib import Path

import pytest

SHIPIT = Path(__file__).resolve().parents[1] / "skills" / "shipit"
sys.path.insert(0, str(SHIPIT))
import roles  # noqa: E402


@pytest.mark.parametrize("newest", [True, False])
def test_shipit_starts_as_a_script_with_the_newest_skills(monkeypatch, tmp_path, newest):
    """No network: the skills beside roles.py are used."""
    calls = []
    monkeypatch.setattr(roles, "update_plugin", lambda: tmp_path if newest else None)
    monkeypatch.setattr(roles.os, "execv", lambda exe, args: calls.append(args) or sys.exit())
    monkeypatch.setattr(roles.os, "execvpe", lambda *a: pytest.fail("a Claude session started"))
    monkeypatch.setattr(sys, "argv", ["roles.py", "shipit", "12"])
    with pytest.raises(SystemExit):
        roles.main()
    assert calls == [[sys.executable, str((tmp_path / "skills" / "shipit" if newest else SHIPIT) / "ship.py"), "12"]]


def test_no_claude_program_keeps_the_installed_version(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", missing)
    assert roles.update_plugin() is None
