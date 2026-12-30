"""A headless Chrome page for the proofs of the reviewer. It opens pages of this computer only.

Use:
    PYTHONPATH=<this folder> uv run --no-project --with playwright==1.66.1 python - <<'PY'
    from browser import open_page
    with open_page("http://localhost:8000") as page:
        page.get_by_role("button", name="Save").click()
        page.get_by_text("Saved").wait_for()
        page.screenshot(path="<R>/proof-1.png")
    PY
It uses the installed Google Chrome with a new, empty profile, so it has no cookies and no logins of the owner.
Each start of Chrome goes through launch_chrome. In a macOS sandbox it raises Sandboxed and starts no browser.
A start is headless. A visible window is for the explicit request of the owner only: launch_chrome refuses it in a process that no_window() names.
"""

import ctypes
import os
import sys
from contextlib import contextmanager

# Chrome finds no host except this computer.
LOCAL_ONLY = "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1"


class Sandboxed(RuntimeError):
    """Chrome cannot run in this process."""


def sandboxed():
    """True when a macOS sandbox holds this process. It asks macOS, so it is right for each provider."""
    if sys.platform != "darwin":
        return False
    return ctypes.CDLL("/usr/lib/libSystem.B.dylib").sandbox_check(os.getpid(), None, 0) == 1


def no_window():
    """Why this process must not open a visible window. "" when it can."""
    if os.environ.get("IRS_UNATTENDED"):  # contracts.session_env sets it, for each provider
        return "no visible window: no owner is in this agent session. Run the browser headless."
    if os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("CI"):
        return "no visible window under pytest or CI. Run the browser headless."
    return ""


def launch_chrome(p, profile=None, **options):
    """Starts the installed Google Chrome with the Playwright object p. With a profile folder, it returns the context of that profile."""
    # A try to start it is too late: in a sandbox Chrome aborts, and macOS shows an alert for each try.
    if sandboxed():
        raise Sandboxed("Chrome cannot start in a macOS sandbox: it crashes there. Run this command outside the sandbox.")
    if not options.get("headless", True) and (why := no_window()):
        raise RuntimeError(why)
    if profile:
        return p.chromium.launch_persistent_context(str(profile), channel="chrome", **options)
    return p.chromium.launch(channel="chrome", **options)


@contextmanager
def open_page(url):
    from playwright.sync_api import sync_playwright  # here: the check above needs no Playwright

    with sync_playwright() as p:
        chrome = launch_chrome(p, args=[LOCAL_ONLY])
        try:
            page = chrome.new_page(viewport={"width": 1280, "height": 800})
            page.goto(url)
            yield page
        finally:
            chrome.close()
