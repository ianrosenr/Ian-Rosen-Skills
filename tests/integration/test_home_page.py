"""The app serves its page itself, with no Docker. Each test talks to the server through HTTP. `docker` is always false here."""
import hashlib
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from home_world import World

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "home"))
import server  # noqa: E402

COOKIE = {"Cookie": "shipit_home=c"}
# Runs home.py, and sends SIGTERM to a thread that is not the main thread, as the system can do. The signal then ends no wait of the main thread.
STOP_ON_ANOTHER_THREAD = """
import os, runpy, signal, sys, threading, time
main, ask = threading.main_thread().ident, sys.argv.pop(1)
def stop():
    while not (os.path.exists(ask) and sys._current_frames()[main].f_code.co_filename == threading.__file__):
        time.sleep(0.01)
    signal.pthread_kill(threading.get_ident(), signal.SIGTERM)
threading.Thread(target=stop, daemon=True).start()
del sys.argv[0]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def free():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def until(test, seconds=30):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if found := test():
            return found
        time.sleep(0.05)
    raise AssertionError("it did not happen")


def program(folder, name, text):
    (folder / name).write_text(f"#!/bin/sh\n{text}\n")
    (folder / name).chmod(0o755)


def ask(port, path, method="GET", headers=(), body=None):
    """(status, headers, text), or None when nothing answers."""
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        c.request(method, path, body, dict(headers))
        r = c.getresponse()
        return r.status, r.headers, r.read().decode()
    except OSError:
        return None
    finally:
        c.close()


class App:
    """`home.py --service` of this branch. docker: the text of the false program, or None when there is no such program."""

    def __init__(self, tmp, docker, port=None, dialog="exit 1", start=()):
        world, self.port = World(tmp), port or free()
        bin_, folder, self.calls = tmp / "bin", tmp / "home", tmp / "calls"
        for name, then in (("open", "exit 1"), ("osascript", dialog)):
            program(bin_, name, f'echo {name} "$@" >> "{self.calls}"; {then}')
        path = world.env["PATH"]
        if docker is None:  # only the programs that the app needs, so a real docker of this computer is not found
            for name in ("git", "ps", "sh", "cat", "env", "touch"):
                (bin_ / name).symlink_to(shutil.which(name))
            (bin_ / "python3").symlink_to(sys.executable)
            path = str(bin_)
        else:
            program(bin_, "docker", f'echo "$@" >> "{self.calls}"\n{docker}')
        folder.mkdir()
        (folder / "browsers.json").write_text(json.dumps([hashlib.sha256(b"c").hexdigest()]))
        (folder / "settings.json").write_text(json.dumps({"root": str(world.root)}))
        env = {**os.environ, **world.env, "PATH": path, "IRS_HOME_FOLDER": str(folder), "IRS_HOME_PORT": str(self.port)}
        for name in ("IRS_PROVIDER", "IRS_HOME_PAGE", "IRS_HOME_VERSION"):
            env.pop(name, None)
        self.log = (tmp / "app.log").open("w+")
        self.process = subprocess.Popen([sys.executable, *start, str(ROOT / "home" / "home.py"), "--service"], env=env, stdout=self.log, stderr=subprocess.STDOUT)

    def said(self):
        self.log.seek(0)
        return self.log.read()

    def called(self):
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def up(self):
        assert until(lambda: self.process.poll() is not None or ask(self.port, "/healthz")) and self.process.poll() is None, self.said()
        return self

    def stop(self):
        self.process.terminate()
        self.process.wait(30)
        self.log.close()


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    x = App(tmp_path_factory.mktemp("app"), "exit 1")
    try:
        yield x.up()
    finally:
        x.stop()


def opens(x):
    status, headers, text = ask(x.port, "/", headers=COOKIE)
    assert status == 200 and "<html" in text and "default-src 'self';" in headers["Content-Security-Policy"]


@pytest.mark.parametrize("docker", [None, "exit 1"], ids=["missing", "fails"])
def test_the_app_opens_with_no_docker(tmp_path, docker):
    x = App(tmp_path, docker)
    try:
        opens(x.up())
        assert x.called() == []  # the port is free: no container goes away, and Docker Desktop does not open
    finally:
        x.stop()


def test_a_stop_signal_that_does_not_wake_the_main_thread_still_stops_the_app(tmp_path):
    script, ask_now = tmp_path / "stop.py", tmp_path / "stop-now"
    script.write_text(STOP_ON_ANOTHER_THREAD)
    x = App(tmp_path, "exit 1", start=(str(script), str(ask_now)))
    try:
        x.up()
        until(lambda: "The page:" in x.said())  # the main thread started all the others
        ask_now.touch()
        assert x.process.wait(10) == 0 and "shipit home stops." in x.said(), x.said()
    finally:
        x.process.kill()
        x.stop()


def test_a_busy_port_removes_only_the_old_container_and_waits_for_the_port(tmp_path):
    held = socket.socket()
    held.bind(("127.0.0.1", 0))
    held.listen()
    removed = tmp_path / "removed"
    x = App(tmp_path, f'touch "{removed}"', held.getsockname()[1])
    try:
        until(lambda: removed.exists() or x.process.poll() is not None)
        assert x.process.poll() is None, x.said()
        held.close()  # the container is gone only now: the app waited
        opens(x.up())
        assert x.called() == ["rm -f shipit-dash"]
    finally:
        held.close()
        x.stop()


@pytest.mark.parametrize("wait, whole", [(0.3, True), (1.5, False)], ids=["slow-reader", "reads-nothing"])
def test_the_time_limit_never_puts_a_second_answer_into_a_large_one(tmp_path, monkeypatch, wait, whole):
    monkeypatch.setattr(server, "IDLE", 0.6 if whole else 0.3)
    home = SimpleNamespace(windows=server.Windows(), doors=server.Doors(tmp_path / "browsers.json"), get=lambda path, query: "x" * 20_000_000)
    s = server.make_server(home)
    threading.Thread(target=s.serve_forever, args=(0.01,), daemon=True).start()
    cookie = f"shipit_home={home.doors.new_cookie()}"
    try:
        with socket.create_connection(("127.0.0.1", s.server_port), 10) as client:
            client.sendall(f"GET /api/big HTTP/1.1\r\nHost: 127.0.0.1:{s.server_port}\r\nCookie: {cookie}\r\nConnection: close\r\n\r\n".encode())
            answer = bytearray()
            for _ in range(4 if whole else 1):  # the slow reader takes longer than IDLE in total, never at one time
                time.sleep(wait)
                size = len(answer) + 4_000_000
                while len(answer) < size and (part := client.recv(65536)):
                    answer += part
            while part := client.recv(65536):
                answer += part
        body = answer.partition(b"\r\n\r\n")[2]
        assert answer.count(b"HTTP/1.1") == 1 and (len(body) == 20_000_002) == whole
    finally:
        s.shutdown()
        s.server_close()


def test_a_new_browser_loads_the_page_and_gets_in_after_the_owner_allows_it(tmp_path):
    x = App(tmp_path, "exit 1", dialog='echo "button returned:Allow"')
    try:
        x.up()
        status, headers, page = ask(x.port, "/")  # no cookie
        assert status == 200 and "default-src 'self';" in headers["Content-Security-Policy"]
        files = {name: ask(x.port, f"/{name}") for name in re.findall(r'(?:src|href)="([^"]+)"', page)}
        assert "app.js" in files and {f[0] for f in files.values()} == {200}
        assert "Let this browser in" in files["app.js"][2]  # the button that the page shows for the 403 of /api/start
        assert [ask(x.port, path)[0] for path in ("/api/start", "/events", "/api/peer")] == [403, 403, 403]
        assert ask(x.port, "/../home.py")[0] == ask(x.port, "/%2e%2e/home.py")[0] == 404
        assert ask(x.port, "/", headers={"Host": "evil.com"})[0] == 403
        status, headers, _ = ask(x.port, "/api/knock", "POST", {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{x.port}"}, "{}")
        assert status == 200
        assert ask(x.port, "/api/start", headers={"Cookie": headers["Set-Cookie"].split(";")[0]})[0] == 200
    finally:
        x.stop()


def test_healthz_answers_with_no_login_only_at_the_address_of_the_app(app):
    assert ask(app.port, "/healthz")[::2] == (200, "ok")
    assert ask(app.port, "/healthz", headers={"Host": "evil.com"})[0] == 403


def test_localhost_goes_to_the_one_address_with_the_same_path_and_query(app):
    host = {"Host": f"localhost:{app.port}"}
    for path in ("/", "/enter?code=a%20b&x=1", "/healthz"):
        status, headers, _ = ask(app.port, path, headers={**host, **COOKIE})
        assert (status, headers["Location"]) == (302, f"http://127.0.0.1:{app.port}{path}")
    assert ask(app.port, "@evil.com/", headers=host)[0] == 403  # not a path: no redirect to another host
    assert ask(app.port, "/", headers={"Host": "localhost:1"})[0] == 403
    for method in ("POST", "PUT"):
        status, headers, _ = ask(app.port, "/api/knock", method, {**host, "Content-Type": "application/json", "Origin": f"http://localhost:{app.port}"}, "{}")
        assert status in (403, 501) and "Location" not in headers
    assert app.called() == []


@pytest.mark.parametrize("method", ["GET", "POST"])
@pytest.mark.parametrize("lines", [["Content-Length: -1"], ["Content-Length: ten"], ["Content-Length: +5"], ["Content-Length: " + "9" * 5000], ["Content-Length: 2", "Content-Length: 40"],
                                   ["Transfer-Encoding: chunked"], ["Content-Length: 2", "Transfer-Encoding: chunked"]], ids=["negative", "word", "sign", "huge", "two", "chunked", "both"])
def test_a_request_with_an_unclear_length_is_refused_and_closed(app, method, lines):
    head = [f"{method} /api/knock HTTP/1.1", f"Host: 127.0.0.1:{app.port}", "Content-Type: application/json", *lines]
    with socket.create_connection(("127.0.0.1", app.port), 5) as s:
        s.sendall(("\r\n".join(head) + "\r\n\r\n").encode())
        answer = b""
        while part := s.recv(4096):  # it ends: the server closed the connection
            answer += part
    assert answer.startswith(b"HTTP/1.1 400 ") and answer.count(b"HTTP/1.1") == 1


def test_a_body_of_a_get_is_not_read_as_the_next_request(app):
    hidden = f"GET /healthz HTTP/1.1\r\nHost: 127.0.0.1:{app.port}\r\n\r\n"
    with socket.create_connection(("127.0.0.1", app.port), 5) as s:
        s.sendall(f"GET /healthz HTTP/1.1\r\nHost: 127.0.0.1:{app.port}\r\nContent-Length: {len(hidden)}\r\n\r\n{hidden}".encode())
        answer = b""
        while part := s.recv(4096):
            answer += part
    assert answer.count(b"HTTP/1.1 200") == 1


def test_a_slow_or_idle_client_is_closed_and_an_event_stream_is_not(tmp_path, monkeypatch):
    assert server.IDLE == 60  # as nginx
    monkeypatch.setattr(server, "IDLE", 0.2)
    home = SimpleNamespace(windows=server.Windows(), doors=server.Doors(tmp_path / "browsers.json"))
    s = server.make_server(home)
    threading.Thread(target=s.serve_forever, args=(0.01,), daemon=True).start()
    cookie = f"shipit_home={home.doors.new_cookie()}"
    head = f"Host: 127.0.0.1:{s.server_port}\r\nCookie: {cookie}\r\n"
    try:
        for start in ("", "GET / HTTP/1.1\r\n", f"POST /api/x HTTP/1.1\r\n{head}Content-Type: application/json\r\nContent-Length: 9\r\n\r\n{{"):
            with socket.create_connection(("127.0.0.1", s.server_port), 5) as client:
                client.sendall(start.encode())
                assert client.recv(100) == b""  # closed by the server, not by the 5 seconds of this client
        with socket.create_connection(("127.0.0.1", s.server_port), 5) as client:  # one byte at a time: the limit is for all headers together
            client.sendall(b"GET /healthz HTTP/1.1\r\n")
            client.settimeout(0.05)
            def closed():
                try:
                    client.sendall(b"a")
                    return client.recv(100) == b""
                except TimeoutError:
                    return False
                except OSError:
                    return True
            until(closed, 5)
        c = http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=5)
        c.request("GET", "/events", headers={"Cookie": cookie})
        stream = c.getresponse()
        time.sleep(0.5)  # the thing that is tested is the time with no data
        home.windows.tell({"type": "late"})
        assert b"late" in stream.readline()
        c.close()
    finally:
        home.windows.tell(None)
        s.shutdown()
        s.server_close()
