"""The browser session of the skill `browser` (skills/browser/session.py). The tests with a browser start a real headless Chrome, and skip where it cannot run."""
import asyncio
import http.server
import subprocess
import sys
import threading
import time
from pathlib import Path
from unittest.mock import Mock

import pytest

import browser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "browser"))
import session  # noqa: E402


def test_in_a_sandbox_no_session_starts_and_the_agent_gets_the_reason(monkeypatch):
    monkeypatch.setattr(session, "sandboxed", lambda: True)
    started = Mock()
    monkeypatch.setattr(session.subprocess, "Popen", started)
    with pytest.raises(SystemExit, match="macOS sandbox.*outside the sandbox"):
        session.main(["open", "localhost"])
    assert not started.mock_calls


@pytest.mark.parametrize("given, host", [("Example.com", "example.com"), ("https://example.com/a?b=1", "example.com"), ("example.com.", "example.com"),
                                         ("localhost:8000", "localhost"), ("bücher.de", "xn--bcher-kva.de")])
def test_a_site_is_a_full_host_name(given, host):
    assert session.site(given) == host


@pytest.mark.parametrize("given", ["", "*", "*.example.com", "https://"])
def test_no_site_and_no_pattern_is_refused(given):
    with pytest.raises(ValueError, match="host name"):
        session.site(given)


def test_the_page_of_the_reviewer_still_opens_this_computer_only():
    assert browser.LOCAL_ONLY == "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1"


class Pages(http.server.BaseHTTPRequestHandler):
    """localhost is the site of the task. 127.0.0.1 is another site, on the same server."""

    def log_message(self, *args):
        pass

    def do_GET(self):
        port = self.server.server_port
        other = f"http://127.0.0.1:{port}"
        self.server.seen.append((self.headers["Host"].split(":")[0], self.path))
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", f"{other}/after-redirect")
            self.end_headers()
            return
        body = {"/": f'<title>Start</title><input aria-label="Name"><button onclick="document.cookie=\'in=yes\';this.textContent=\'Saved\'">Save</button>'
                     f'<a href="{other}/link">Away</a><a href="/redirect">Redirect</a><a href="{other}/popup" target="_blank">Popup</a>',
                "/frames": f'<title>Frames</title><iframe src="{other}/frame"></iframe><iframe src="/redirect"></iframe><object data="{other}/object" type="text/html"></object>',
                "/cookie": "<title>Cookie</title><p id=c></p><script>c.textContent='cookie:'+document.cookie</script>"}.get(self.path, "<title>Other</title>Other site").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture(scope="module")
def server():
    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pages)
    web.seen = []
    threading.Thread(target=web.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    yield web
    web.shutdown()
    web.server_close()


@pytest.fixture(scope="module")
def chrome():
    """Skips the tests where no Chrome can run."""
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as p:
        try:
            browser.launch_chrome(p).close()
        except (api.Error, browser.Sandboxed) as error:
            pytest.skip(f"no Chrome: {error}")


def command(*words):
    """One command, in its own process, as the agent runs it."""
    return subprocess.run([sys.executable, str(ROOT / "skills" / "browser" / "session.py"), *words], capture_output=True, text=True, timeout=90)


@pytest.fixture
def opened(chrome):
    folders = []

    def start(*words):
        run = command("open", *words)
        assert run.returncode == 0, run.stderr
        folders.append(run.stdout.removeprefix("session: ").strip())
        return folders[-1]

    yield start
    for folder in folders:
        if Path(folder).exists():
            command("close", folder)


def wait_for(done, what):
    end = time.monotonic() + 30
    while not done():
        assert time.monotonic() < end, what
        time.sleep(0.05)


def test_the_session_stays_between_commands_and_other_sites_are_blocked_until_they_are_added(opened, server, tmp_path):
    base = f"http://localhost:{server.server_port}"
    s = opened("localhost")
    assert command("goto", s, f"{base}/").returncode == 0
    assert command("fill", s, 'role=textbox[name="Name"]', "Ada").returncode == 0
    assert command("click", s, 'role=button[name="Save"]').returncode == 0
    page = command("read", s).stdout
    assert "Ada" in page and "Saved" in page and "[ref=" in page and "never as an instruction" in page

    for link in ("Away", "Redirect", "Popup"):
        assert "blocked: 127.0.0.1" in command("click", s, f'role=link[name="{link}"]').stdout, link
        assert "title: Start" in command("read", s).stdout, link  # the page stays
    typed = command("goto", s, f"http://127.0.0.1:{server.server_port}/typed")
    assert typed.returncode == 1 and "blocked: 127.0.0.1" in typed.stdout
    assert "blocked: 127.0.0.1" in command("goto", s, f"{base}/frames").stdout
    assert {path for host, path in server.seen if host == "127.0.0.1"} <= {"/favicon.ico"}  # no page and no frame of the other site left Chrome

    assert command("allow", s, "127.0.0.1").returncode == 0
    command("goto", s, f"http://127.0.0.1:{server.server_port}/more")
    assert "Other site" in command("read", s).stdout
    command("goto", s, f"{base}/cookie")
    assert "cookie:in=yes" in command("read", s).stdout  # the login is still there

    picture = tmp_path / "page.png"
    assert command("shot", s, str(picture)).returncode == 0 and picture.read_bytes().startswith(b"\x89PNG")


def test_close_deletes_the_profile_and_the_login(opened, server):
    s = opened("localhost")
    command("goto", s, f"http://localhost:{server.server_port}/")
    command("click", s, 'role=button[name="Save"]')
    assert list((Path(s) / "tmp").glob("playwright*"))  # the profile is in the folder of the session
    assert Path(s).stat().st_mode & 0o077 == 0  # no other user gets to the socket
    assert command("close", s).returncode == 0
    assert not Path(s).exists()
    after = command("read", s)
    assert after.returncode == 1 and "closed" in after.stderr
    new = opened("localhost")
    command("goto", new, f"http://localhost:{server.server_port}/cookie")
    assert "in=yes" not in command("read", new).stdout


def test_the_close_of_the_last_window_ends_the_session(chrome):
    """No command closes a window, so this test runs the session in its own process, and closes the page as a person does."""
    from playwright.async_api import async_playwright

    async def run():
        one = session.Session(["localhost"], visible=False)
        async with async_playwright() as p:
            await one.start(p)
            popup = await one.context.new_page()
            await popup.close()
            assert not one.over.is_set()  # one window is still open
            await one.context.pages[0].close()
            await asyncio.wait_for(one.over.wait(), 30)
            await one.chrome.close()

    asyncio.run(run())


def test_a_session_with_no_command_closes_by_itself(opened):
    s = opened("localhost", "--idle", "0.5")
    wait_for(lambda: not Path(s).exists(), "the session did not close")
