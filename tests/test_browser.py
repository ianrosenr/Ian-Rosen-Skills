"""Chrome starts through one function, and never inside a macOS sandbox (skills/shipit/browser.py). No test here starts Chrome."""
import re
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest

import browser

ROOT = Path(__file__).resolve().parents[1]
BROWSER = ROOT / "skills" / "shipit" / "browser.py"


def test_in_a_sandbox_no_browser_starts_and_the_error_says_what_to_do(monkeypatch):
    monkeypatch.setattr(browser, "sandboxed", lambda: True)
    p = Mock()
    with pytest.raises(browser.Sandboxed, match="macOS sandbox.*outside the sandbox"):
        browser.launch_chrome(p)
    assert not p.chromium.mock_calls


def test_open_page_starts_no_browser_in_a_sandbox(monkeypatch):
    monkeypatch.setattr(browser, "sandboxed", lambda: True)
    playwright = MagicMock()  # a false Playwright, so no code here can start the real Chrome
    monkeypatch.setitem(sys.modules, "playwright", playwright)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", playwright.sync_api)
    with pytest.raises(browser.Sandboxed), browser.open_page("http://localhost"):
        pass
    assert not playwright.sync_api.sync_playwright.return_value.__enter__.return_value.chromium.mock_calls


def test_outside_a_sandbox_chrome_starts_one_time_with_the_options_of_the_caller(monkeypatch):
    monkeypatch.setattr(browser, "sandboxed", lambda: False)
    p = Mock()
    assert browser.launch_chrome(p, args=["--x"]) is p.chromium.launch.return_value
    p.chromium.launch.assert_called_once_with(channel="chrome", args=["--x"])


def test_another_system_is_no_sandbox_and_loads_no_library_of_macos(monkeypatch):
    monkeypatch.setattr(browser.sys, "platform", "linux")
    monkeypatch.setattr(browser.ctypes, "CDLL", Mock(side_effect=AssertionError("not on Linux")))
    assert browser.sandboxed() is False


@pytest.mark.skipif(sys.platform != "darwin", reason="the sandbox of macOS")
def test_the_real_check_finds_the_sandbox_of_macos():
    if browser.sandboxed():
        pytest.skip("this process is in a sandbox already, and sandbox-exec cannot start a second one")
    code = "import sys; sys.path.insert(0, sys.argv[1]); import browser; print(browser.sandboxed())"
    run = subprocess.run(["sandbox-exec", "-p", "(version 1)(allow default)", sys.executable, "-c", code, str(BROWSER.parent)],
                         capture_output=True, text=True, timeout=30, check=True)
    assert run.stdout.strip() == "True"


def test_only_browser_py_starts_a_browser():
    names = subprocess.run(["git", "ls-files", "-z", "*.py"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\0")
    paths = [ROOT / x for x in names if x and not x.startswith("tests/cases/") and "vendor" not in Path(x).parts]
    assert [x for x in paths if x != BROWSER and re.search(r"chromium\.launch\w*\(", x.read_text())] == []
