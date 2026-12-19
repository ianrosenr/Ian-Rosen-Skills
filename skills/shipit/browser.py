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
"""

from contextlib import contextmanager

from playwright.sync_api import sync_playwright

# Chrome finds no host except this computer.
LOCAL_ONLY = "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1"


@contextmanager
def open_page(url):
    with sync_playwright() as p:
        chrome = p.chromium.launch(channel="chrome", args=[LOCAL_ONLY])
        try:
            page = chrome.new_page(viewport={"width": 1280, "height": 800})
            page.goto(url)
            yield page
        finally:
            chrome.close()
