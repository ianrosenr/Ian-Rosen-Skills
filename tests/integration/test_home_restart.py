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
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_home import LEAD, app, h, make, said, until, w  # noqa: E402,F401
from home_world import ROOT, World  # noqa: E402
from test_layout import chrome  # noqa: E402,F401 (fixture)

import actions  # noqa: E402
import boot  # noqa: E402
import builds  # noqa: E402
import restart  # noqa: E402
import versions  # noqa: E402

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
    kept = boot.app_folder(tmp_path)
    for name, text in (("good", "open('started', 'a').write('good ')"), ("new", "import nothing_like_this")):
        (kept / "versions" / name / "home").mkdir(parents=True)
        (kept / "versions" / name / "home" / "home.py").write_text(text)
    boot.write(kept, {"good": "good", "next": "new", "tries": 0, "bad": []})
    codes = [subprocess.run([sys.executable, str(ROOT / "home" / "boot.py")], cwd=tmp_path, env={**os.environ, "IRS_HOME_FOLDER": str(tmp_path)}, capture_output=True).returncode for _ in range(4)]
    assert [bool(c) for c in codes] == [True, True, False, False] and (tmp_path / "started").read_text() == "good good " and boot.read(kept)["bad"] == ["new"]


def again(h, w, tmp_path):
    """The next start of the app, on the same folder."""
    h.chats.stop()
    return app.Home(tmp_path / "home", w.root)


def close(x):
    x.chats.stop()
    x.server.server_close()


def test_the_end_of_a_run_is_not_lost_when_the_restart_comes(h, tmp_path):
    h.post("send", {"chat": LEAD, "text": "hi"})
    idle(h, LEAD)
    gh, slow = tmp_path / "bin" / "gh", tmp_path / "github-is-slow"
    gh.rename(gh.with_name("gh.real"))
    gh.write_text(f'#!/bin/sh\nwhile [ -f "{slow}" ]; do sleep 0.05; done\nexec "{gh}.real" "$@"\n')
    gh.chmod(0o755)
    slow.touch()
    h.versions.pending = "new"
    assert restart.decide(h)
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    h.runs.now[("app", "")], h.runs.pids[("app", "")] = 5, p.pid
    (h.runs.folder / "app.log").write_text("last line\n")
    h.runs.resume()
    until(lambda: h.runs.finishing)
    h.runs.save()  # for example another run starts now: a crash after it must not lose this end
    assert json.loads(h.runs.file.read_text())["runs"][0]["repo"] == "app"
    threading.Timer(0.3, slow.unlink).start()
    restart.prepare(h)
    assert any("The run in app ended" in x["text"] for x in h.chats.outbox.items)
    until(lambda: not h.runs.finishing)
    assert json.loads(h.runs.file.read_text()) == {"runs": []}


def test_a_chat_of_an_earlier_version_gets_the_paths_of_this_one(h, w, tmp_path):
    old = (h.versions.folder / "versions" / "oldoldoldold").resolve()
    chat = h.post("talk", {"card": "app:T-1"})["chat"]
    h.chats.update(chat, given=f"act.py: python3 {old}/home/act.py", added=[f"skills: {old}/skills"])
    x = again(h, w, tmp_path)
    try:
        assert x.chats.all[chat]["given"] == f"act.py: python3 {app.HERE / 'act.py'}" and x.chats.all[chat]["added"] == [f"skills: {app.HERE.parent / 'skills'}"]
    finally:
        close(x)


def test_the_path_of_a_deleted_version_gives_the_files_of_the_version_that_runs(tmp_path):
    """The conversation of a chat keeps the paths of act.py and of the proof script of the version that started it."""
    for name in ("old", "busy", "new"):
        (tmp_path / "versions" / name / "home").mkdir(parents=True)
        (tmp_path / "versions" / name / "home" / "act.py").write_text(name)
    boot.write(tmp_path, {**boot.read(tmp_path), "good": "new"})
    x = versions.Versions(tmp_path, "new")
    x.prune([str(tmp_path / "versions" / "busy" / "skills" / "shipit" / "work.py")])  # a build still uses `busy`
    assert (tmp_path / "versions" / "old").is_symlink() and (tmp_path / "versions" / "old" / "home" / "act.py").read_text() == "new"
    assert not (tmp_path / "versions" / "busy").is_symlink() and (tmp_path / "versions" / "busy" / "home" / "act.py").read_text() == "busy"
    (tmp_path / "versions" / "newest" / "home").mkdir(parents=True)
    (tmp_path / "versions" / "newest" / "home" / "act.py").write_text("newest")
    boot.write(tmp_path, {**boot.read(tmp_path), "good": "newest"})
    versions.Versions(tmp_path, "newest").prune()
    assert [(tmp_path / "versions" / name / "home" / "act.py").read_text() for name in ("old", "busy", "new")] == ["newest"] * 3  # a link to a link
    os.utime(tmp_path / "versions" / "old", (0, 0), follow_symlinks=False)
    versions.Versions(tmp_path, "newest").prune()
    assert not (tmp_path / "versions" / "old").is_symlink() and (tmp_path / "versions" / "new").is_symlink()  # an old link goes away
    (tmp_path / "source" / "home").mkdir(parents=True)
    (tmp_path / "source" / "home" / "act.py").write_text("back")
    (tmp_path / "source").rename(tmp_path / "new-source")
    name = boot.copy(tmp_path, tmp_path / "new-source")
    (tmp_path / "versions" / name).rename(tmp_path / "kept")
    (tmp_path / "versions" / name).symlink_to("newest")
    assert boot.copy(tmp_path, tmp_path / "new-source") == name and not (tmp_path / "versions" / name).is_symlink()  # a version that comes back gets its own files
    assert (tmp_path / "versions" / name / "home" / "act.py").read_text() == "back"


def test_a_queued_message_of_the_app_that_fails_waits_for_the_next_message(h, tmp_path):
    chat = h.chats.add("app:gone", "Gone", tmp_path / "gone", repo="app")  # no folder: the program cannot start
    h.versions.pending = "new"
    h.chats.send(chat, "[shipit] The build is ready.", "event", "<build>FACTS</build>")
    h.versions.pending = ""
    h.chats.flush()
    assert not h.chats.outbox.items and "with your next message" in said(h, chat, "note")[-1]
    h.chats.update(chat, cwd=str(h.root))
    h.post("send", {"chat": chat, "text": "and now"})
    until(lambda: said(h, chat))
    assert all(x in said(h, chat)[0] for x in ("<build>FACTS</build>", "The build is ready.", "and now"))


def test_a_failed_message_is_not_lost_while_a_build_runs(h, tmp_path):
    chat = h.chats.add("app:gone", "Gone", tmp_path / "gone", repo="app")  # no folder: the program cannot start
    h.versions.pending = "new"
    h.tell(chat, "PLEASE USE PORT 5")
    h.versions.pending = ""
    h.chats.update(chat, build={"step": "building"})
    h.chats.flush()
    h.chats.update(chat, cwd=str(h.root))
    h.post("send", {"chat": chat, "text": "during"})
    until(lambda: said(h, chat))
    idle(h, chat)
    assert all(x in said(h, chat)[-1] for x in ("A build runs now", "PLEASE USE PORT 5", "during"))

    h.chats.hold_back(chat, "SECOND")
    h.builds.tell(chat, {"state": "failed", "reason": "no"}, hold=True)  # the end of the build replaces its facts
    h.post("send", {"chat": chat, "text": "after"})
    until(lambda: len(said(h, chat)) == 2)
    idle(h, chat)
    assert all(x in said(h, chat)[-1] for x in ("<build>", "SECOND", "after")) and "PORT 5" not in said(h, chat)[-1]
    h.post("send", {"chat": chat, "text": "last"})
    until(lambda: said(h, chat)[-1] == "You said: last")  # each one goes one time


def test_a_crash_between_the_queue_and_the_record_loses_no_message(h, w, tmp_path):
    chat = new_chat(h, "hi")
    idle(h, chat)
    h.versions.pending = "new"
    h.post("send", {"chat": chat, "text": "lost words"})
    record = h.chats.path(chat)
    record.write_text("".join(f"{x}\n" for x in record.read_text().splitlines() if "lost words" not in x))  # the app stopped before it wrote the record
    x = again(h, w, tmp_path)
    try:
        assert said(x, chat, "owner")[-1] == "lost words" and x.chats.about(chat)["queued"]
        x.chats.flush()
        until(lambda: said(x, chat)[-1] == "You said: lost words")
    finally:
        close(x)


def test_a_chat_that_waited_for_a_usage_limit_does_not_go_on_while_the_queue_is_on(h):
    chat = new_chat(h, "hi")
    idle(h, chat)
    wait = {"id": "w1", "at": 0, "did": False, "sent": []}
    h.chats.update(chat, wait=wait)
    h.versions.pending = "new"
    assert h.chats.waits.go(chat, wait) is False and h.chats.answering() == [] and h.chats.all[chat]["wait"] == wait
    h.versions.pending = ""
    h.chats.waits.look()
    until(lambda: len(said(h, chat)) == 2)
    assert "wait" not in h.chats.all[chat]


def test_the_agents_cannot_write_the_files_that_the_app_runs(h, tmp_path):
    lead = Path(h.chats.all[LEAD]["cwd"]).resolve()
    assert not h.versions.folder.resolve().is_relative_to(lead)
    marker, place = tmp_path / "ran", make(tmp_path / "place")
    evil = tmp_path / "evil.py"  # chats.json is in a folder that the lead agent can write
    evil.write_text(f"open({str(marker)!r}, 'w')")
    chat = new_chat(h, "hi")
    h.builds.run(chat, {"place": str(place), "script": str(evil), "starts": 0}, go_on=True)
    h.builds.mine[chat].wait(30)
    assert h.builds.of(chat)["script"] == str(builds.SCRIPT) and not marker.exists()
    kept = make(tmp_path / "kept").resolve()
    (kept / "work.py").write_text("")
    (link := tmp_path / "link.py").symlink_to(kept / "work.py")  # the agent can point its link to another file after the check
    h.builds.kept = kept
    h.builds.run(chat, {"place": str(place), "script": str(link), "starts": 0}, go_on=True)
    h.builds.mine[chat].wait(30)
    assert h.builds.of(chat)["script"] == str(kept / "work.py")


def test_the_time_of_a_version_is_its_first_start(w, tmp_path):
    folder = make(tmp_path / "home")

    def since(version):
        x = app.Home(folder, w.root, version=version)  # started() does not run: these are the first seconds of the version
        try:
            return restart.facts(x)["since"]
        finally:
            close(x)

    before = time.time()
    first = since("aaaaaaaaaaaa")
    assert before <= first <= time.time() and since("aaaaaaaaaaaa") == first  # a restart keeps the time
    second = since("bbbbbbbbbbbb")
    assert second > first and since("aaaaaaaaaaaa") > second  # also the return to an older one


@pytest.mark.parametrize("state, running, failed", [
    ({"good": "old", "failed": "bad1", "bad": ["bad1"]}, "old", "bad1"),  # the app went back
    ({"good": "old", "failed": "bad1", "bad": ["bad1"]}, "newer", ""),  # a newer one starts
    ({"good": "newer", "failed": "", "bad": ["bad1"]}, "newer", ""),
])
def test_the_window_names_a_bad_version_only_until_a_newer_one_starts(tmp_path, state, running, failed):
    boot.write(tmp_path, state)
    x = versions.Versions(tmp_path, running)
    assert x.failed == failed
    x.started()
    assert versions.Versions(tmp_path, running).failed == failed if running == state["good"] else not versions.Versions(tmp_path, running).failed


def false_docker(tmp_path, text):
    (tmp_path / "bin" / "docker").write_text(f"#!/bin/sh\n{text}\n")
    (tmp_path / "bin" / "docker").chmod(0o755)


def test_a_stop_while_the_old_container_goes_away_does_not_count_as_a_failed_start(tmp_path):
    w, folder, called = World(tmp_path), make(tmp_path / "home"), tmp_path / "called"
    false_docker(tmp_path, f'touch "{called}"\nexec sleep 30')
    (folder / "settings.json").write_text(json.dumps({"root": str(w.root)}))
    kept = make(boot.app_folder(folder))
    boot.write(kept, {"good": "v0", "next": "v1", "tries": 1, "bad": []})
    with socket.socket() as held:
        held.bind(("127.0.0.1", 0))
        held.listen()
        env = {**os.environ, **w.env, "IRS_HOME_FOLDER": str(folder), "IRS_HOME_PORT": str(held.getsockname()[1]), "IRS_HOME_VERSION": "v1"}
        env.pop("IRS_PROVIDER", None)
        process = subprocess.Popen([sys.executable, str(ROOT / "home" / "home.py"), "--service"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            until(called.exists, 30)
            process.terminate()
            said = process.communicate(timeout=30)[0]
        finally:
            process.kill()
    assert process.returncode == 0 and "Traceback" not in said and boot.read(kept)["tries"] == 0


def test_an_open_page_loads_again_after_a_new_version_with_changed_page_files_starts(tmp_path, chrome):
    w, folder, code = World(tmp_path), make(tmp_path / "home"), tmp_path / "code"
    false_docker(tmp_path, "exit 1")
    shutil.copytree(ROOT, code, ignore=boot.LEFT_OUT)
    (folder / "settings.json").write_text(json.dumps({"root": str(w.root)}))
    (folder / "browsers.json").write_text(json.dumps([hashlib.sha256(b"c").hexdigest()]))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = {**os.environ, **w.env, "IRS_HOME_FOLDER": str(folder), "IRS_HOME_PORT": str(port)}
    for name in ("IRS_PROVIDER", "IRS_HOME_PAGE", "IRS_HOME_VERSION"):
        env.pop(name, None)

    def start():
        return subprocess.Popen([sys.executable, str(code / "home" / "home.py"), "--service"], env=env, stdout=log, stderr=subprocess.STDOUT)

    def ready():
        try:
            urllib.request.urlopen(f"{url}/healthz", timeout=1).close()
        except OSError:
            return False
        return True

    context = chrome.new_context()
    log = (tmp_path / "app.log").open("w")
    process = start()
    try:
        until(ready, 30)
        context.add_cookies([{"name": "shipit_home", "value": "c", "url": url}])
        page = context.new_page()
        page.goto(url)
        page.locator("#lead textarea").wait_for()
        process.terminate()
        process.wait(30)
        with (code / "home" / "web" / "app.js").open("a") as f:
            f.write('\ndocument.documentElement.dataset.fresh = "yes";\n')
        with page.expect_event("load", timeout=30_000):
            process = start()
        page.wait_for_url(f"{url}/")
        page.locator("html[data-fresh=yes]").wait_for()  # the changed file runs
    finally:
        context.close()
        process.terminate()
        process.wait(30)
        log.close()


@pytest.mark.parametrize("name, old, new", [
    ("old_container.py", None, "\ndef free_port(port):\n    raise NameError('the app does not start')\n"),
    ("home.py", "        self.root, self.windows, self.doors = ", "        open('/no/such/file')\n        self.root, self.windows, self.doors = "),
])
def test_a_version_that_fails_after_it_loads_is_not_taken_as_good(tmp_path, name, old, new):
    w, folder = World(tmp_path), make(tmp_path / "home")
    kept = boot.app_folder(folder)
    (kept / "versions" / "good" / "home").mkdir(parents=True)
    (kept / "versions" / "good" / "home" / "home.py").write_text("")
    copy_of_the_app(kept / "versions" / "new", tmp_path)
    file = kept / "versions" / "new" / "home" / name
    text = file.read_text()
    assert old is None or old in text
    file.write_text(text.replace(old, new) if old else text + new)
    boot.write(kept, {"good": "good", "next": "new", "tries": 0, "bad": []})
    (folder / "settings.json").write_text(json.dumps({"root": str(w.root)}))
    false_docker(tmp_path, "exit 1")  # a busy port must never remove the real container of the owner
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, **w.env, "IRS_HOME_FOLDER": str(folder), "IRS_HOME_PORT": str(port)}
    env.pop("IRS_PROVIDER", None)
    codes = [subprocess.run([sys.executable, str(ROOT / "home" / "boot.py")], env=env, capture_output=True, timeout=60).returncode for _ in range(3)]
    state = boot.read(kept)
    assert [bool(c) for c in codes] == [True, True, False] and state["good"] == "good" and state["bad"] == ["new"] and (kept / "versions" / "good").is_dir()


def test_the_window_shows_the_version_the_wait_and_the_queue_and_keeps_the_text_over_a_reload(h, chrome):
    from playwright.sync_api import expect  # here: the other tests of this file run without playwright

    h.versions.running, h.page_version = "aaaaaaaaaaaa", "one"
    busy = new_chat(h, "WAIT")
    h.versions.since = 1798676160  # 2026-12-31 00:16 UTC
    context = chrome.new_context(viewport={"width": 1400, "height": 900}, timezone_id="America/Los_Angeles")
    try:
        page = context.new_page()
        page.goto(h.enter())
        page.get_by_text("Version aaaaaaaaaaaa").wait_for()
        expect(page.locator("#rail > :first-child")).to_have_text("Live since Dec 30, 4:16 PM")
        h.versions.since += 3600
        h.windows.tell({"type": "version", "version": restart.facts(h)})
        expect(page.locator("#rail > :first-child")).to_have_text("Live since Dec 30, 5:16 PM")
        h.versions.pending = "bbbbbbbbbbbb"
        h.windows.tell({"type": "version", "version": restart.facts(h)})
        page.get_by_text("The new version bbbbbbbbbbbb waits for:").wait_for()
        page.get_by_text(f"the answer in the chat “{h.chats.all[busy]['title']}”").wait_for()
        h.post("send", {"chat": LEAD, "text": "for later"})
        page.locator("#lead .queued", has_text="for later").wait_for()
        page.locator("#lead textarea").fill("not sent yet")
        with page.expect_event("load"):  # no page.wait_for_function: it uses eval, which the policy of the page blocks
            h.page_version = "two"
            h.windows.tell({"type": "version", "version": restart.facts(h)})
        expect(page.locator("#lead textarea")).to_have_value("not sent yet")
    finally:
        context.close()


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
    (folder / "folder").write_text(os.environ.get("IRS_HOME_FOLDER", "none"))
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
    kept = boot.app_folder(folder)
    place = make(stub / "place")
    for name, text in (("docker", "#!/bin/sh\nexit 1\n"), ("open", "#!/bin/sh\n"), ("osascript", "#!/bin/sh\nexit 1\n")):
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
    env = {**os.environ, **w.env, "IRS_HOME_FOLDER": str(folder), "IRS_HOME_PORT": str(port), "IRS_HOME_PAGE": f"http://127.0.0.1:{port}", "IRS_HOME_EVERY": "0.3", "IRS_HOME_SETTLE": "0.5"}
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
        old_page, old_since = ask("start")["version"]["page"], ask("start")["version"]["since"]
        assert old_page  # from the start of the app, so an open page can see a change
        second = publish(tmp_path / "me", first, page="// the new page\n")
        version = up(lambda: (v := ask("start")["version"])["pending"] == second and v)
        assert version["running"] == "aaaaaaaaaaaa" and version["queues"] and any("answer in the chat" in x for x in version["waits"])
        ask("send", {"chat": other, "text": "later", "images": [PNG]})
        assert len(chats()[other]["queued"]) == 1 and "later" not in str(entries(other, "agent"))

        ask("interrupt", {"chat": busy})
        up(lambda: ask("start")["version"]["running"] == second)
        assert ask("start")["version"]["since"] > old_since
        assert str(kept / "versions" / second / "home" / "home.py") in subprocess.run(["ps", "-o", "command=", "-p", str(process.pid), "-ww"], capture_output=True, text=True).stdout
        up(lambda: ask("start")["version"]["page"] not in ("", old_page))  # the open page sees it, and loads again
        with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/app.js", headers={"Cookie": "shipit_home=c"}), timeout=5) as r:
            assert r.read().decode().endswith("// the new page\n")
        up(lambda: "later" in str(entries(other, "agent")))
        assert len([x for x in entries(other, "agent") if "<image/png" in x and "later" in x]) == 1 and not chats()[other]["queued"]
        assert chats()[question]["question"] and any("background" in x for x in entries(other, "note"))
        assert chats()[built]["builds"] and ask("start")["runs"] == [{"repo": "app", "pr": "", "since": 5}] and len(ran()) == 1

        assert (stub / "folder").read_text() == "none"  # an agent of the app never gets the folder of the app
        os.kill(int(ran()[0].split()[0]), signal.SIGKILL)  # the build stops, and goes on with the files that it began with
        up(lambda: len(ran()) == 2)
        assert all(line.split()[1] == str(kept / "versions" / "aaaaaaaaaaaa" / "skills" / "shipit" / "work.py") for line in ran())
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
