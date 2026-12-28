"""Free tests of the test container of shipit home: its own values, who has it, and its walls. No Docker. Run: uv run --with pytest pytest tests/test_try_home.py"""
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import threading

import pytest

import home_world  # noqa: F401  (it adds home/ to the path)
import page
import server
import try_home


@pytest.fixture
def mine(tmp_path, monkeypatch):
    """The test container of a false home folder."""
    folder = tmp_path.resolve() / "me"
    monkeypatch.setenv("HOME", str(folder))
    monkeypatch.setattr(try_home, "DATA", folder / "data")
    monkeypatch.setattr(try_home, "LOCK", folder / "data.lock")
    monkeypatch.setattr(try_home, "remove", lambda: None)
    (folder / "data").mkdir(parents=True)
    return folder


def test_each_value_of_the_test_is_another_one_than_the_real_one():
    used = dict(re.findall(r"\$\{(\w+):-([^}]*)\}", page.COMPOSE.read_text()))
    assert used == {"IRS_HOME_NAME": "shipit-dash", "IRS_HOME_PORT": "4749", "IRS_HOME_PAGE_PORT": "4747", "IRS_HOME_RESTART": "unless-stopped", "PAGE_VERSION": "latest"}
    assert all(try_home.SETTINGS[k] != v for k, v in used.items() if k != "PAGE_VERSION")
    assert not (try_home.DATA.parent / "home").is_relative_to(try_home.DATA)
    show = [sys.executable, "-c", "import page; print(page.URL, page.PORT)"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("IRS_HOME")}
    said = [subprocess.run(show, cwd=page.COMPOSE.parents[1], env={**env, **more}, capture_output=True, text=True).stdout.strip() for more in ({}, try_home.SETTINGS)]
    assert said == ["http://127.0.0.1:4747 4749", "http://localhost:4757 4759"]


def test_the_image_build_changes_only_the_port_of_the_app():
    build = (page.COMPOSE.parent / "Dockerfile").read_text()
    old = re.search(r"s/(host[^/]+)/", build)[1]
    assert "ARG APP_PORT=4749" in build and (page.COMPOSE.parent / "nginx.conf").read_text().count(old) == 1


def test_the_test_app_answers_only_at_its_own_address(monkeypatch):
    monkeypatch.setattr(page, "URL", try_home.SETTINGS["IRS_HOME_PAGE"])
    s = server.make_server(None)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    said = {}
    for host in ("localhost:4757", "127.0.0.1:4747"):
        c = http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=5)
        c.request("GET", "/", headers={"Host": host})
        said[host] = c.getresponse().read().decode()
    s.shutdown()
    s.server_close()
    assert "not logged in" in said["localhost:4757"] and "wrong address" in said["127.0.0.1:4747"]


def test_a_second_agent_waits_and_cannot_stop_the_first(mine, monkeypatch, capsys):
    first = try_home.LOCK.open("a+")
    assert not try_home.taken(first)
    try_home.write(first, who="/one", what="a-branch", pid=1)
    monkeypatch.setattr(try_home, "caller", lambda: "/two")
    monkeypatch.setattr(try_home, "end", lambda pid: pytest.fail("it stopped the first one"))
    with pytest.raises(SystemExit, match="a-branch, from /one"):
        try_home.stop(False)
    monkeypatch.setattr(try_home.time, "sleep", lambda _: first.close())  # the first one ends
    monkeypatch.setattr(try_home, "get_code", lambda what: sys.exit("its turn"))
    try_home.DATA.rmdir()
    with pytest.raises(SystemExit, match="its turn"):
        try_home.start("b-branch")
    assert "waits until it is free" in capsys.readouterr().out and json.loads(try_home.LOCK.read_text())["what"] == "b-branch"


def test_a_start_from_the_same_folder_replaces_the_test(mine, monkeypatch):
    first, ended = try_home.LOCK.open("a+"), []
    try_home.taken(first)
    try_home.write(first, who="/one", what="a-branch", pid=77)
    monkeypatch.setattr(try_home, "caller", lambda: "/one")
    monkeypatch.setattr(try_home, "end", lambda pid: (ended.append(pid), first.close()))
    monkeypatch.setattr(try_home.time, "sleep", lambda _: None)
    monkeypatch.setattr(try_home, "get_code", lambda what: sys.exit("its turn"))
    try_home.DATA.rmdir()
    with pytest.raises(SystemExit, match="its turn"):
        try_home.start("b-branch")
    assert ended == [77]


@pytest.mark.skipif(not shutil.which("sandbox-exec"), reason="only macOS has this sandbox")
def test_the_app_of_a_branch_cannot_reach_the_files_or_the_network(mine):
    (mine / "secret").write_text("x")
    (mine / "data" / "own").write_text("x")
    s = server.make_server(None)
    port = s.server_port
    code = f"""
import socket
def can(work):
    try: work(); return 1
    except OSError: return 0
print(can(lambda: open({str(mine / 'data' / 'own')!r}).read()), can(lambda: open({str(mine / 'data' / 'new')!r}, "w")), can(lambda: open({str(mine / 'secret')!r}).read()),
      can(lambda: open({str(mine / 'secret')!r}, "a")), can(lambda: open({str(mine.parent / 'new')!r}, "w")), can(lambda: socket.create_connection(("127.0.0.1", {port}), 2)))"""
    r = subprocess.run(["sandbox-exec", "-p", try_home.sandbox(), sys.executable, "-c", code], env=try_home.app_env(), cwd="/", capture_output=True, text=True)
    s.server_close()
    assert r.stdout.split() == ["1", "1", "0", "0", "0", "0"], r.stderr
    assert not {k for k in try_home.app_env() if "TOKEN" in k or "KEY" in k}
