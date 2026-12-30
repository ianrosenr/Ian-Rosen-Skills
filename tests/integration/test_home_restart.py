"""shipit home and a new version: what delays the restart, the queue of messages, and a real restart of a test copy of the app."""
import base64
import hashlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_home import LEAD, app, h, make, said, until, w  # noqa: E402,F401
from home_world import ROOT, World  # noqa: E402

import actions  # noqa: E402
import boot  # noqa: E402
import restart  # noqa: E402

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\0" * 20).decode()


def new_chat(h, text):
    chat = h.post("new", {"repo": "app"})["chat"]
    h.post("send", {"chat": chat, "text": text})
    time.sleep(0.002)  # the id of a chat is its time in milliseconds
    return chat


def idle(h, chat):
    until(lambda: chat not in h.chats.answering())


def test_only_answers_delay_the_restart_and_new_messages_wait_in_the_queue(h):
    question = new_chat(h, "PROPOSE")  # a question in the text of the agent
    idle(h, question)
    other = new_chat(h, "hi")
    idle(h, other)
    busy = new_chat(h, "WAIT")
    h.versions.pending = "new"
    assert restart.waits(h) == [f"the answer in the chat “{h.chats.all[busy]['title']}”"] and restart.queues(h)
    h.events_pending = 1  # a short step of the app ends first
    assert not restart.decide(h) and "a message for the lead agent" in restart.waits(h)
    h.events_pending = 0

    h.post("send", {"chat": other, "text": "first", "images": [PNG]})
    assert h.tell(other, "second").startswith("A new version of the app waits")
    h.chats.send(other, "[shipit] The build is ready.", "event", "<build>facts</build>")
    h.post("send", {"chat": other, "text": "third"})
    h.chats.flush()  # the queue is on, so nothing goes
    assert len(h.chats.about(other)["queued"]) == 4 and said(h, other) == ["You said: hi"] and h.chats.answering() == [busy]
    with pytest.raises(ValueError, match="Compact does not start now"):
        h.post("compact", {"chat": other})

    h.post("interrupt", {"chat": busy})
    idle(h, busy)
    assert restart.decide(h) and said(h, other) == ["You said: hi"]  # the text question of a chat does not delay it
    with pytest.raises(ValueError, match="starts again now"):
        h.post("run", {"repo": "app"})


def test_an_open_question_turns_the_queue_off_and_the_queued_messages_go_in_order(h):
    other = new_chat(h, "hi")
    idle(h, other)
    busy = new_chat(h, "WAIT")
    h.versions.pending = "new"
    h.post("send", {"chat": other, "text": "first", "images": [PNG]})
    h.post("send", {"chat": other, "text": "second"})
    asks = h.chats.add("app:asks", "Asks", h.root, repo="app")
    h.versions.pending = ""
    h.post("send", {"chat": asks, "text": "ASK"})
    until(lambda: h.chats.about(asks)["asks"])
    h.versions.pending = "new"
    assert not restart.queues(h) and "an open question in the chat “Asks”" in restart.waits(h) and busy in h.chats.answering()
    h.chats.flush()
    until(lambda: len(said(h, other)) == 2)
    assert said(h, other)[1].startswith("You said: <image/png") and said(h, other)[1].endswith("first\n\nsecond") and not h.chats.about(other)["queued"]
    h.post("send", {"chat": other, "text": "third"})  # the chats work as usual
    until(lambda: said(h, other)[-1] == "You said: third")


def test_a_program_in_a_terminal_delays_the_restart_and_the_window_names_it(h):
    h.versions.pending = "new"
    h.terminals.open(h.root, "app", command=["sh", "-c", "sleep 30 & wait"])
    try:
        until(lambda: restart.waits(h))
        assert h.get("start", {})["version"]["waits"] == ["a program in the terminal “app 1”"] and not restart.queues(h) and not restart.decide(h)
    finally:
        h.terminals.stop()


def test_a_queued_message_goes_one_time_after_a_crash(h, w, tmp_path):
    chat = new_chat(h, "hi")
    idle(h, chat)
    h.versions.pending = "new"
    h.post("send", {"chat": chat, "text": "kept"})
    h.post("send", {"chat": LEAD, "text": "half"})
    h.chats.outbox.mark([x for x in h.chats.outbox.items if x["chat"] == LEAD])  # the app stopped while it gave this one to the agent
    h.chats.stop()  # no more of the first app

    again = app.Home(tmp_path / "home", w.root)
    try:
        again.chats.flush()
        again.chats.flush()
        until(lambda: said(again, chat)[-1] == "You said: kept")
        assert [x for x in said(again, chat) if "kept" in x] == ["You said: kept"]
        assert "half" in said(again, LEAD, "note")[-1] and not any("half" in x for x in said(again, LEAD)) and not again.chats.outbox.items
    finally:
        again.chats.stop()
        again.server.server_close()


def test_a_run_of_an_earlier_start_shows_and_ends_one_time(w, tmp_path):
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", "skills/shipit/roles.py"])
    folder, ended = make(tmp_path / "runs"), []
    (folder / "runs.json").write_text(json.dumps({"runs": [{"repo": "app", "pr": "", "since": 5, "pid": p.pid}]}))
    (folder / "app.log").write_text("last line\n")
    runs = actions.Runs(folder, lambda *a: ended.append(a))
    assert runs.active() == [{"repo": "app", "pr": "", "since": 5}]
    runs.resume()
    p.kill()
    until(lambda: ended and not runs.finishing)
    assert ended[0][:2] == ("app", "") and ended[0][3] == "last line" and len(ended) == 1 and actions.Runs(folder, None).active() == []


def test_a_new_version_that_does_not_start_leaves_the_last_good_one(tmp_path):
    for name, text in (("good", "open('started', 'a').write('good ')"), ("new", "import nothing_like_this")):
        make(tmp_path / "versions") and make(tmp_path / "versions" / name) and make(tmp_path / "versions" / name / "home")
        (tmp_path / "versions" / name / "home" / "home.py").write_text(text)
    boot.write(tmp_path, {"good": "good", "next": "new", "tries": 0, "bad": []})
    codes = [subprocess.run([sys.executable, str(ROOT / "home" / "boot.py")], cwd=tmp_path, env={**os.environ, "IRS_HOME_FOLDER": str(tmp_path)}, capture_output=True).returncode for _ in range(4)]
    assert [bool(c) for c in codes] == [True, True, False, False] and (tmp_path / "started").read_text() == "good good " and boot.read(tmp_path)["bad"] == ["new"]


# ---------------------------------------------------------------- a real restart


def copy_of_the_app(target, stub):
    """A version of the skills. Its work.py, when it runs as a build, only says where it is, and waits for the file `end`."""
    shutil.copytree(ROOT, target, ignore=boot.LEFT_OUT)
    work = target / "skills" / "shipit" / "work.py"
    text = work.read_text()
    at = text.index("\nimport ")
    work.write_text(text[:at] + f"""
import json, os, pathlib, sys, time
if __name__ == "__main__":
    folder = pathlib.Path({str(stub)!r})
    with (folder / "ran").open("a") as f:
        f.write(f"{{os.getpid()}} {{__file__}}\\n")
    while not (folder / "end").exists():
        time.sleep(0.05)
    (folder / "place" / "result.json").write_text(json.dumps({{"pid": os.getpid(), "state": "pr", "url": "https://github.com/me/app/pull/7"}}))
    sys.exit()
""" + text[at:])


def publish(home, source, broken=False, page=""):
    """A merge: the marketplace of Claude Code gets a new commit, and the plugin cache gets its folder."""
    market = home / ".claude" / "plugins" / "marketplaces" / "irskills"
    if not market.exists():
        market.mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=market, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", f"{time.time_ns()}"], cwd=market, check=True)
    name = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], cwd=market, capture_output=True, text=True).stdout.strip()
    target = home / ".claude" / "plugins" / "cache" / "irskills" / "irs" / name
    shutil.copytree(source, target)
    with (target / "home" / "web" / "app.js").open("a") as f:
        f.write(page)
    if broken:
        with (target / "skills" / "shipit" / "rounds.py").open("a") as f:
            f.write("\nimport nothing_like_this\n")
    return name


def test_a_real_restart_with_a_build_a_question_a_busy_chat_and_a_queued_message(tmp_path):
    w, folder, stub = World(tmp_path), make(tmp_path / "home"), make(tmp_path / "stub")
    place = make(stub / "place")
    for name, text in (("docker", '#!/bin/sh\n[ "$1" = info ]\n'), ("open", "#!/bin/sh\n"), ("osascript", "#!/bin/sh\nexit 1\n")):
        (tmp_path / "bin" / name).write_text(text)
        (tmp_path / "bin" / name).chmod(0o755)
    first = tmp_path / "aaaaaaaaaaaa"
    copy_of_the_app(first, stub)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    (folder / "browsers.json").write_text(json.dumps([hashlib.sha256(b"c").hexdigest()]))
    (folder / "settings.json").write_text(json.dumps({"root": str(w.root)}))
    make(folder / "chats")
    built = "app:work-build"
    (folder / "chats" / "chats.json").write_text(json.dumps({built: {
        "id": built, "title": "Builds", "cwd": str(w.app), "mode": "home-work", "given": "", "provider": "claude", "repo": "app", "item": "", "added": [], "session": "s1", "started": False, "at": 1,
        "build": {"place": str(place), "shown": 0, "starts": 0, "step": "Starts", "line": "Starts", "began": time.time(), "moved": time.time(), "pid": 999999}}}))
    run = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)", "skills/shipit/roles.py"])
    make(folder / "runs")
    (folder / "runs" / "runs.json").write_text(json.dumps({"runs": [{"repo": "app", "pr": "", "since": 5, "pid": run.pid}]}))
    (folder / "runs" / "app.log").write_text("last line\n")
    env = {**os.environ, **w.env, "IRS_HOME_FOLDER": str(folder), "IRS_HOME_PORT": str(port), "IRS_HOME_PAGE": f"http://127.0.0.1:{port}", "IRS_HOME_EVERY": "0.3"}
    env.pop("IRS_PROVIDER", None)

    def ask(path, data=None):
        url = f"http://127.0.0.1:{port}/api/{path}"
        request = urllib.request.Request(url, None if data is None else json.dumps(data).encode(), {"Cookie": "shipit_home=c", "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=5) as r:
            return json.load(r)

    def up(test, seconds=40):
        def quiet_test():
            try:
                return test()
            except (OSError, urllib.error.URLError, ValueError):
                return None
        return until(quiet_test, seconds)

    def chats():
        return {c["id"]: c for c in ask("start")["chats"]}

    def entries(chat, role):
        return [e["text"] for e in ask(f"chat?id={chat}")["entries"] if e["role"] == role]

    def new(text, expect):
        chat = ask("new", {"repo": "app"})["chat"]
        ask("send", {"chat": chat, "text": text})
        up(lambda: expect(chats()[chat]))
        return chat

    def ran():
        return (stub / "ran").read_text().splitlines() if (stub / "ran").exists() else []

    log = (tmp_path / "app.log").open("w")
    process = subprocess.Popen([sys.executable, str(first / "home" / "boot.py")], env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        up(lambda: ask("start")["version"]["running"] == "aaaaaaaaaaaa")
        up(lambda: len(ran()) == 1)
        ask("send", {"chat": LEAD, "text": "hi"})
        question = new("PROPOSE", lambda c: c["question"])
        other = new("BACKGROUND", lambda c: not c["busy"])
        busy = new("WAIT", lambda c: c["busy"])

        bad = publish(tmp_path / "me", first, broken=True)
        up(lambda: ask("start")["version"]["failed"] == bad)
        old_page = ask("start")["version"]["page"]
        second = publish(tmp_path / "me", first, page="// the new page\n")
        version = up(lambda: (v := ask("start")["version"])["pending"] == second and v)
        assert version["running"] == "aaaaaaaaaaaa" and version["queues"] and any("answer in the chat" in x for x in version["waits"])
        ask("send", {"chat": other, "text": "later", "images": [PNG]})
        assert len(chats()[other]["queued"]) == 1 and "later" not in str(entries(other, "agent"))

        ask("interrupt", {"chat": busy})
        up(lambda: ask("start")["version"]["running"] == second)
        assert str(folder / "versions" / second / "home" / "home.py") in subprocess.run(["ps", "-o", "command=", "-p", str(process.pid), "-ww"], capture_output=True, text=True).stdout
        up(lambda: ask("start")["version"]["page"] not in ("", old_page))  # the open page sees it, and loads again
        with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/app.js", headers={"Cookie": "shipit_home=c"}), timeout=5) as r:
            assert r.read().decode().endswith("// the new page\n")
        up(lambda: "later" in str(entries(other, "agent")))
        assert len([x for x in entries(other, "agent") if "<image/png" in x and "later" in x]) == 1 and not chats()[other]["queued"]
        assert chats()[question]["question"] and any("background" in x for x in entries(other, "note"))
        assert chats()[built]["builds"] and ask("start")["runs"] == [{"repo": "app", "pr": "", "since": 5}] and len(ran()) == 1

        os.kill(int(ran()[0].split()[0]), signal.SIGKILL)  # the build stops, and goes on with the files that it began with
        up(lambda: len(ran()) == 2)
        assert all(line.split()[1] == str(folder / "versions" / "aaaaaaaaaaaa" / "skills" / "shipit" / "work.py") for line in ran())
        (stub / "end").touch()
        run.kill()
        run.wait()
        up(lambda: not chats()[built]["builds"] and not ask("start")["runs"])
        up(lambda: any("The run in app ended" in x for x in entries(LEAD, "event")))
        time.sleep(1)  # a second result would come now
        assert len([x for x in entries(built, "event") if "The build is ready" in x]) == 1 and len([x for x in entries(LEAD, "event") if "The run in app ended" in x]) == 1
    finally:
        (stub / "end").touch()
        run.kill()
        process.terminate()
        process.wait(30)
        log.close()
        print((tmp_path / "app.log").read_text()[-3000:])
