"""Free unit tests for the plugin update. Run: uv run --with pytest pytest tests/test_update.py"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import roles  # noqa: E402
import wave  # noqa: E402


@pytest.fixture
def started(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(wave, "PLUGINS", tmp_path)
    monkeypatch.setattr(wave, "PLUGIN_ROOT", tmp_path / "cache" / "old")
    monkeypatch.setattr(wave.os, "execv", lambda exe, args: calls.append(args))
    return calls


def test_wave_continues_with_the_newest_skills(started, monkeypatch, tmp_path):
    new = tmp_path / "cache" / "new"
    monkeypatch.setattr(wave, "update_plugin", lambda: new)
    wave.use_newest_skills()
    assert started[0][1] == str(new / "skills" / "shipit" / "wave.py")


@pytest.mark.parametrize("newest", [None, "old"])
def test_wave_keeps_its_skills(started, monkeypatch, tmp_path, newest):
    monkeypatch.setattr(wave, "update_plugin", lambda: newest and tmp_path / "cache" / newest)
    wave.use_newest_skills()
    assert started == []


def test_a_clone_never_updates(started, monkeypatch, tmp_path):
    monkeypatch.setattr(wave, "PLUGIN_ROOT", tmp_path / "clone")
    monkeypatch.setattr(wave, "update_plugin", lambda: pytest.fail("updated"))
    wave.use_newest_skills()


def test_no_claude_program_keeps_the_installed_version(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", missing)
    assert roles.update_plugin() is None
