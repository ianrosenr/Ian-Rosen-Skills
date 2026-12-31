"""Free tests of the test container of shipit home: its own values, who has it, and its walls. No Docker. Run: uv run --with pytest pytest tests/test_try_home.py"""
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

import home_world  # noqa: F401  (it adds home/ to the path)
import old_container
import page
import server
import try_home
import try_home_app

ROOT = try_home.ROOT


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
    compose = (ROOT / "home" / "container" / "compose.yaml").read_text()
    assert f"name: {try_home.NAME}\n" in compose and f"container_name: {try_home.NAME}\n" in compose and try_home.NAME != old_container.NAME
    assert f'"127.0.0.1:{try_home.PAGE}:8080"' in compose and f'APP_PORT: "{try_home.SETTINGS["IRS_HOME_PORT"]}"' in compose and 'restart: "no"' in compose
    assert not (try_home.DATA.parent / "home").is_relative_to(try_home.DATA)
    show = [sys.executable, "-c", "import page; print(page.URL, page.PORT)"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("IRS_HOME")}
    said = [subprocess.run(show, cwd=ROOT / "home", env={**env, **more}, capture_output=True, text=True).stdout.strip() for more in ({}, try_home.SETTINGS)]
    assert said == ["http://127.0.0.1:4747 4747", "http://localhost:4757 4759"]


def test_the_image_build_changes_only_the_port_of_the_app():
    build = (ROOT / "home" / "container" / "Dockerfile").read_text()
    old = re.search(r"s/(host[^/]+)/", build)[1]
    assert "ARG APP_PORT=4749" in build and (ROOT / "home" / "container" / "nginx.conf").read_text().count(old) == 1


def test_the_test_app_answers_only_at_its_own_address(monkeypatch):
    monkeypatch.setattr(page, "URL", try_home.SETTINGS["IRS_HOME_PAGE"])
    s = server.make_server(None)
    threading.Thread(target=s.serve_forever, args=(0.01,), daemon=True).start()
    said = {}
    for host in ("localhost:4757", "127.0.0.1:4747"):
        c = http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=5)
        c.request("GET", "/api/start", headers={"Host": host})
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


def branch(files):
    """The code of a false branch, where get_code puts it."""
    for name in ("page.py", "container/compose.yaml", "container/Dockerfile", "container/nginx.conf", "web/index.html", *files):
        file = try_home.DATA / "code" / "home" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"branch {name}")


def test_docker_and_its_starter_get_nothing_that_the_app_of_a_branch_can_change(mine, monkeypatch):
    branch(["container/.env"])
    monkeypatch.setenv("DUMMY_TOKEN", "x")
    seen = {}

    def starter(*args, env, timeout):
        build = Path(args[3]).parents[1]  # docker compose -f <build>/container/compose.yaml
        seen.update(env=env, build=build, files={str(p.relative_to(build)): p.read_text() for p in build.rglob("*") if p.is_file()})
        return subprocess.CompletedProcess(args, 1, "", "stop here")

    monkeypatch.setattr(try_home, "run", starter)
    monkeypatch.setattr(try_home.shutil, "which", lambda name: name)
    monkeypatch.setattr(try_home.subprocess, "Popen", lambda *a, **k: type("App", (), {"kill": lambda s: None, "wait": lambda s: None})())
    monkeypatch.setattr(try_home.signal, "signal", lambda *a: None)
    with pytest.raises(SystemExit, match="stop here"):
        try_home.hold(os.open(mine / "data.lock", os.O_RDWR | os.O_CREAT))
    assert not seen["build"].is_relative_to(try_home.DATA)  # the sandbox lets the app write only in DATA
    real = try_home.ROOT / "home"
    assert seen["files"] == {"container/compose.yaml": (real / "container" / "compose.yaml").read_text(),
                             **{n: f"branch {n}" for n in ("container/Dockerfile", "container/nginx.conf", "web/index.html")}}
    assert "DUMMY_TOKEN" not in seen["env"] and seen["env"]["IRS_HOME_PORT"] == try_home.SETTINGS["IRS_HOME_PORT"]


@pytest.mark.parametrize("name", ["web", "web/secret", "container/Dockerfile"])
def test_a_branch_cannot_put_a_file_of_the_owner_in_the_image(mine, name):
    (mine / "secret").write_text("x")
    branch([])
    link = try_home.DATA / "code" / "home" / name
    shutil.rmtree(link) if link.is_dir() else link.unlink(missing_ok=True)
    link.symlink_to(mine if name == "web" else mine / "secret")
    with pytest.raises(SystemExit, match="a link"):
        try_home.build_input()


def test_the_false_ps_answers_for_a_wave_that_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(os, "environ", dict(os.environ))
    try_home_app.world(tmp_path / "world")
    ask = lambda pid: subprocess.run(["ps", "-o", "command=", "-p", str(pid)], env=os.environ, capture_output=True, text=True).stdout.strip()
    done = subprocess.Popen(["true"])
    done.wait()
    assert shutil.which("ps", path=os.environ["PATH"]) == str(tmp_path / "world" / "bin" / "ps")
    assert [ask(os.getpid()), ask(done.pid)] == ["python3 ship.py", ""]


def test_the_stop_file_of_the_false_shipit_works_from_another_folder(tmp_path, monkeypatch):
    log = tmp_path / "app" / ".git" / "shipit" / "wave.log"  # the false shipit writes it after the lock
    log.parent.mkdir(parents=True)
    (tmp_path / "other").mkdir()

    def start():
        log.unlink(missing_ok=True)
        run = subprocess.Popen([sys.executable, "-c", try_home_app.SHIPIT], cwd=tmp_path / "app", env={**os.environ, "HOME": str(tmp_path)})
        limit = time.time() + 5
        while not (log.exists() and log.stat().st_size) and time.time() < limit:
            time.sleep(0.05)
        return run

    runs = [start()]
    try:
        monkeypatch.chdir(tmp_path / "other")  # the app runs in another folder
        stop = Path(json.loads((tmp_path / ".claude/shipit/waves/me--app.lock").read_text())["stop"])
        stop.parent.mkdir(exist_ok=True)  # as home/actions.py does
        stop.touch()
        assert runs[0].wait(timeout=5) == 0
        runs.append(start())  # a new start removes the old stop file
        assert not stop.exists()
        with pytest.raises(subprocess.TimeoutExpired):
            runs[1].wait(timeout=2)  # it continues to run
    finally:
        for run in runs:
            run.kill()
            run.wait()


@pytest.mark.skipif(not shutil.which("sandbox-exec"), reason="only macOS has this sandbox")
def test_the_app_of_a_branch_cannot_run_the_real_ps(mine):
    r = subprocess.run(["sandbox-exec", "-p", try_home.sandbox(), "/bin/ps", "eww", "-p", str(os.getpid())], env=try_home.app_env(), cwd="/", capture_output=True, text=True)
    assert r.returncode and not r.stdout, r.stdout[:200]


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


GOOD = "http://localhost:4757/enter?code=Ab_1-c"


@pytest.mark.parametrize("kind, text", [("file", GOOD), ("link", GOOD), ("file", "other words"), ("file", GOOD + "\nmore"), ("file", GOOD + "a" * 500), ("folder", "")])
def test_start_prints_only_a_link_to_the_test_page(mine, monkeypatch, capsys, kind, text):
    def holder(*args, **more):
        ready = try_home.DATA / "ready"
        if kind == "file":
            ready.write_text(text)
        elif kind == "folder":
            ready.mkdir()
        else:
            (mine / "other").write_text(text)
            ready.symlink_to(mine / "other")
        return type("Held", (), {"pid": 1, "poll": lambda s: None, "wait": lambda s: None})()

    monkeypatch.setattr(try_home, "get_code", lambda what: None)
    monkeypatch.setattr(try_home.subprocess, "Popen", holder)
    monkeypatch.setattr(try_home, "caller", lambda: "/one")
    ended = []
    monkeypatch.setattr(try_home, "end", ended.append)
    try_home.DATA.rmdir()
    if (kind, text) == ("file", GOOD):
        try_home.start("a-branch")
        assert GOOD in capsys.readouterr().out and not ended
    else:
        with pytest.raises(SystemExit, match="did not start"):
            try_home.start("a-branch")
        assert text not in capsys.readouterr().out or not text
        assert ended == [1]
