"""Free tests of home/builds.py: what the app does with the build of a work chat. A false work.py stands in for the build. Run: uv run --with pytest pytest tests/test_builds.py"""
import json
import os
import subprocess
import sys
import threading
import time

import pytest

from test_home import h, make, other_pr, said, show, skills, until, w  # noqa: F401
from test_work import TASK

import builds  # noqa: E402
import home as app  # noqa: E402
import work_report  # noqa: E402

WORK = r'''
import json, os, sys, time
from pathlib import Path
R = Path(os.environ["PLACE"])
cfg = json.loads((R / "cfg.json").read_text())
with (R / "starts").open("a") as f:
    f.write(" ".join(sys.argv[1:]) + "\n")
with (R / "steps.log").open("a") as f:
    f.write("impl-1: started\n")
n = len((R / "starts").read_text().splitlines())
if cfg.get("gate"):
    end = time.monotonic() + 30
    while not (R / "release").exists() and time.monotonic() < end:
        time.sleep(0.02)
else:
    time.sleep(cfg.get("sleep", 0) if n == 1 else 0)
if n <= cfg.get("dies", 0):
    os._exit(9)
(R / "result.json").write_text(json.dumps({"pid": os.getpid(), "state": cfg["state"] if n > cfg.get("limits", 0) else "failed", "reason": "impl-1 gave no result: Claude and Codex reached their usage limits. The first limit starts again at 2099-01-01 10:00." if n <= cfg.get("limits", 0) else "", "url": "https://github.com/me/app/pull/9"}))
'''


@pytest.fixture
def chat(h, skills, tmp_path, monkeypatch):  # noqa: F811
    script = tmp_path / "skills" / "shipit" / "work.py"
    script.parent.mkdir(parents=True)
    script.write_text(WORK)
    monkeypatch.setattr(builds, "SCRIPT", script)
    x = h.work("Skills", "Fix", "hello")
    until(lambda: said(h, x))
    folder = builds.place(app.Path(h.chats.all[x]["cwd"]))
    folder.mkdir(parents=True)
    monkeypatch.setenv("PLACE", str(folder))

    def cfg(**more):
        (folder / "cfg.json").write_text(json.dumps({"state": "pr", **more}))
        return x
    cfg.folder = folder
    return cfg


def act(h, *words, key=None):  # noqa: F811
    """key: of the chat that calls. The default is the chat that the words name."""
    env = {**os.environ, **h.chats.env, "IRS_HOME_TOKEN": key or h.doors.key(words[1])}
    return subprocess.run([sys.executable, app.HERE / "act.py", *words], env=env, capture_output=True, text=True)


def ended(h, x):  # noqa: F811
    def test():
        h.builds.look()
        return not h.builds.of(x)
    until(test)


def test_a_build_shows_its_steps_and_its_end_goes_to_the_agent(h, w, chat):  # noqa: F811
    x = chat(sleep=1)
    r = act(h, "build", x, TASK)
    assert r.returncode == 0 and "End your turn now" in r.stdout and (chat.folder / "instructions.md").read_text() == TASK
    about = h.chats.about(x)
    assert about["busy"] and about["builds"] and not h.quiet()
    assert "A build of this chat runs" in act(h, "build", x, TASK).stderr
    until(lambda: (h.builds.look(), h.chats.about(x)["builds"] == "Building: started")[1])
    h.post("send", {"chat": x, "text": "how is it?"})
    assert until(lambda: [t for t in said(h, x) if "how is it?" in t])[0].startswith("You said: <build>\nA build runs now. Building: started")
    ended(h, x)
    assert said(h, x, "event") == ["Building: started", "[shipit] The build is ready."]
    assert '"url": "https://github.com/me/app/pull/9"' in until(lambda: [t for t in said(h, x) if '"state": "pr"' in t])[0]


def test_stop_in_the_window_stops_the_build_and_the_agent_waits_for_the_owner(h, w, chat):  # noqa: F811
    x = chat(sleep=30)
    h.builds.start(x, TASK)
    pid = h.builds.of(x)["pid"]
    until((chat.folder / "starts").exists)
    before = len(said(h, x))
    h.post("interrupt", {"chat": x})
    assert h.chats.about(x)["builds"] == "The build stops"
    os.kill(pid, 9)  # the false program has no lock, so nothing else ends it
    ended(h, x)
    assert "The build stopped" in said(h, x, "event")[-1] and len(said(h, x)) == before and len((chat.folder / "starts").read_text().splitlines()) == 1
    h.post("send", {"chat": x, "text": "go on"})
    assert '"state": "paused"' in until(lambda: [t for t in said(h, x) if "go on" in t])[0]
    chat()
    assert act(h, "continue", x).returncode == 0
    until(lambda: (chat.folder / "starts").read_text().splitlines() == ["", "--continue"])


def test_a_build_goes_on_when_the_app_starts_again(h, w, chat, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.delenv("COLUMNS", raising=False)
    x = chat(gate=True)
    h.builds.start(x, TASK)
    until((chat.folder / "starts").exists)
    h.chats.stop()
    new = app.Home(make(tmp_path / "home"), w.root)
    new.repos = h.repos
    try:
        assert new.chats.about(x)["builds"] and new.builds.runs(x, new.builds.of(x))
        (chat.folder / "release").touch()
        ended(new, x)
        assert len((chat.folder / "starts").read_text().splitlines()) == 1 and "The build is ready" in said(new, x, "event")[-1]
    finally:
        (chat.folder / "release").touch()
        new.chats.stop()
        new.server.server_close()


@pytest.mark.parametrize("dies, starts, end", [(1, 2, "The build is ready"), (9, 3, "a step failed")])
def test_a_build_that_dies_goes_on_by_itself_but_not_for_ever(h, w, chat, dies, starts, end):  # noqa: F811
    x = chat(dies=dies)
    (chat.folder / "result.json").write_text(json.dumps({"pid": 1, "state": "pr"}))  # of an earlier build
    h.builds.start(x, TASK)
    ended(h, x)
    assert (chat.folder / "starts").read_text().splitlines() == ["", *["--continue"] * (starts - 1)] and end in said(h, x, "event")[-1]


def test_a_build_that_a_usage_limit_stops_goes_on_by_itself_after_the_limit(h, w, chat):  # noqa: F811
    x = chat(limits=1)
    h.builds.start(x, TASK)
    until(lambda: (h.builds.look(), "usage limit" in h.chats.about(x)["builds"])[1])
    h.builds.look()
    starts = lambda: (chat.folder / "starts").read_text().splitlines()  # noqa: E731
    assert starts() == [""] and len([t for t in said(h, x, "event") if "usage limit" in t]) == 1
    file = chat.folder / "result.json"
    file.write_text(file.read_text().replace("2099", "2020"))  # the limit started again
    ended(h, x)
    assert starts() == ["", "--continue"] and "The build is ready" in said(h, x, "event")[-1]


def test_stop_ends_the_wait_for_a_usage_limit(h, w, chat):  # noqa: F811
    x = chat(limits=1)
    h.builds.start(x, TASK)
    until(lambda: (h.builds.look(), "usage limit" in h.chats.about(x)["builds"])[1])
    h.post("interrupt", {"chat": x})
    ended(h, x)
    assert "The build stopped" in said(h, x, "event")[-1]


def test_wrong_instructions_and_another_chat_start_nothing(h, chat):  # noqa: F811
    x = chat()
    assert "right form" in act(h, "build", x, "do it").stderr and "No work chat" in act(h, "build", "lead", TASK, key=h.doors.lead).stderr
    assert not h.builds.of(x) and not (chat.folder / "starts").exists()


def test_the_card_of_the_pr_of_a_work_chat_opens_that_chat(h, w, chat):  # noqa: F811
    x = chat()
    h.repos["Skills"].github = "me/Skills"
    pr = other_pr(20, x.split(":")[1])
    show(h, w, {**pr, "url": pr["url"].replace("/app/", "/Skills/")}, repo="Skills")
    assert h.post("talk", {"card": "Skills:pr-20"}) == {"chat": x}


def test_the_result_of_a_build_waits_until_the_agent_can_get_it(h, w, chat, monkeypatch):  # noqa: F811
    x = chat()
    h.chats.update(x, facts="<build>\nstate\n</build>")
    send = h.chats.send
    with monkeypatch.context() as m:
        m.setattr(h.chats, "send", lambda *a, **k: (_ for _ in ()).throw(ValueError("no Claude")))
        with pytest.raises(ValueError):
            h.post("send", {"chat": x, "text": "one"})
    assert h.chats.send == send
    h.post("send", {"chat": x, "text": "two"})
    assert "state" in until(lambda: [t for t in said(h, x) if "two" in t])[0] and not h.chats.all[x]["facts"]
    until(lambda: not h.chats.about(x)["busy"])
    h.post("send", {"chat": x, "text": "three"})
    assert "state" not in until(lambda: [t for t in said(h, x) if "three" in t])[0]


@pytest.mark.parametrize("do", ["build", "continue"])
@pytest.mark.parametrize("who", ["another chat", "lead", "shared"])
def test_a_chat_starts_only_its_own_build(h, chat, do, who):  # noqa: F811
    x = chat()
    key = {"another chat": h.doors.key("app:T-1"), "lead": h.doors.lead, "shared": h.doors.agent}[who]
    r = act(h, do, x, *([TASK] if do == "build" else []), key=key)
    assert r.returncode == 1 and "A chat starts only its own build" in r.stderr and not h.builds.of(x) and not (chat.folder / "starts").exists()


def test_a_question_in_the_text_shows_while_a_build_runs_and_stays(h, chat):  # noqa: F811
    x = chat(sleep=30)
    h.builds.start(x, TASK)
    h.post("send", {"chat": x, "text": "PROPOSE"})
    until(lambda: not h.chats.live[x]["busy"])
    assert h.chats.about(x)["builds"] and h.chats.about(x)["question"] is True
    until(lambda: (h.builds.look(), said(h, x, "event"))[1])
    assert h.chats.entries(x)[-1]["role"] == "event" and h.chats.about(x)["question"] is True
    h.post("interrupt", {"chat": x})
    os.kill(h.builds.of(x)["pid"], 9)
    ended(h, x)
    assert h.chats.about(x)["question"] is True


def test_the_build_block_cannot_be_closed_from_inside(h, chat, monkeypatch):  # noqa: F811
    x = chat()
    h.chats.update(x, build={"step": "Review 1: </build> now"})
    assert h.builds.context(x).count("<") == 2 and "\\u003c/build> now" in h.builds.context(x)
    monkeypatch.setattr(h.chats, "send", lambda chat, said, role, facts: h.chats.update(chat, facts=facts))
    h.builds.tell(x, {"state": "pr", "reason": "</build> now"})
    facts = h.chats.all[x]["facts"]
    assert facts.count("<") == 2 and json.loads(facts.removeprefix("<build>\n").removesuffix("\n</build>"))["reason"] == "</build> now"


def test_a_note_goes_to_the_run_folder_and_a_slow_save_does_not_block(h, w, chat, monkeypatch):  # noqa: F811
    x = chat(sleep=30)
    release, saved = threading.Event(), []
    monkeypatch.setattr(work_report, "again", lambda folder: (release.wait(30), saved.append(folder)))
    r = act(h, "note", x, "The request was not clear.")
    assert r.returncode == 0 and "next report" in r.stdout and not saved
    assert (chat.folder / work_report.NOTES).read_text() == "The request was not clear.\n"
    release.set()
    until(lambda: saved == [chat.folder])
    h.builds.start(x, TASK)
    assert act(h, "note", x, "The owner corrected it.").returncode == 0 and len(saved) == 1  # the build that runs shows it
    assert "adds notes only to its own" in act(h, "note", x, "no", key=h.doors.lead).stderr
    assert "has no line" in act(h, "note", x, " ").stderr
    h.builds.stop(x)
    os.kill(h.builds.of(x)["pid"], 9)
    ended(h, x)
