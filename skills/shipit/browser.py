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


def launch_chrome(p, profile=None, **options):
    """Starts the installed Google Chrome with the Playwright object p. With a profile folder, it returns the context of that profile."""
    # A try to start it is too late: in a sandbox Chrome aborts, and macOS shows an alert for each try.
    if sandboxed():
        raise Sandboxed("Chrome cannot start in a macOS sandbox: it crashes there. Run this command outside the sandbox.")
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
