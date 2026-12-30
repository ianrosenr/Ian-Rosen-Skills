"""Free tests of home/builds.py: what the app does with the build of a work chat. A false work.py stands in for the build. Run: uv run --with pytest pytest tests/test_builds.py"""
import json
import os
import subprocess
import sys
import threading
import time
from contextlib import suppress
from types import SimpleNamespace

import pytest

from test_home import h, make, other_pr, said, show, skills, until, w  # noqa: F401
from test_work import TASK

import build_line  # noqa: E402
import build_news  # noqa: E402
import build_wait  # noqa: E402
import builds  # noqa: E402
import home as app  # noqa: E402
import providers  # noqa: E402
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
    until(lambda: (h.builds.look(), h.chats.about(x)["builds"] == "Building, 0 min")[1])
    h.post("send", {"chat": x, "text": "how is it?"})
    assert until(lambda: [t for t in said(h, x) if "how is it?" in t])[0].startswith("You said: <build>\nA build runs now. Building: started")
    ended(h, x)
    assert said(h, x, "event") == ["[shipit] The build is ready."]
    assert '"url": "https://github.com/me/app/pull/9"' in until(lambda: [t for t in said(h, x) if '"state": "pr"' in t])[0]


@pytest.mark.parametrize("provider", list(providers.PROVIDERS))
def test_a_queued_compaction_lets_a_build_go_on_and_the_chat_gets_its_result(h, w, chat, monkeypatch, provider):  # noqa: F811
    x = chat(gate=True)
    h.chats.move(x, provider)
    for text in ("one", "two"):
        before = len(said(h, x))
        h.post("send", {"chat": x, "text": text})
        until(lambda: len(said(h, x)) > before and not h.chats.live[x]["busy"])
    h.builds.start(x, TASK)
    old, held, finish = h.chats.all[x]["session"], [], h.chats.compacted
    monkeypatch.setattr(h.chats, "compacted", lambda *a: held.append(a))  # the compaction does not end before the build
    h.post("compact", {"chat": x})  # just after a turn: it waits for the pause
    about = h.chats.about(x)
    assert about["queued"] and about["builds"] and not about["compacts"]
    h.chats.calm[x] -= 3  # the pause holds
    h.chats.look_queued()
    about = h.chats.about(x)
    assert about["compacts"] and about["builds"] and not about["queued"]
    until(lambda: held)
    assert h.builds.of(x)  # the build goes on
    (chat.folder / "release").touch()
    ended(h, x)
    finish(*held[0])
    assert h.chats.all[x]["session"] != old
    until(lambda: not h.chats.about(x)["busy"])
    got = lambda: json.dumps([w.calls(provider), said(h, x)])  # the false claude answers with the message, and the false codex logs it
    assert until(lambda: "The build is ready" in got() and "pull/9" in got())
    assert "[shipit] The build is ready." in said(h, x, "event")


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
    monkeypatch.setenv("COLUMNS", "20")  # ps must give the whole command also then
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


def test_a_build_that_a_usage_limit_stops_goes_on_by_itself_after_the_limit(h, w, chat, later):  # noqa: F811
    x = chat(limits=1)
    h.builds.start(x, TASK)
    until(lambda: (h.builds.look(), "usage limit" in h.chats.about(x)["builds"])[1])
    h.builds.look()
    starts = lambda: (chat.folder / "starts").read_text().splitlines()  # noqa: E731
    assert starts() == [""] and len([t for t in said(h, x, "event") if "usage limit" in t]) == 1
    later(h, 60)
    assert "usage limit" in h.chats.about(x)["builds"] and not [t for t in said(h, x, "event") if "No progress" in t]  # the wait stays in the line
    later(h, -60)  # the clock goes back: the files of the next start have the time of the computer
    file = chat.folder / "result.json"
    file.write_text(file.read_text().replace("2099", "2020"))  # the limit started again
    ended(h, x)
    assert not [t for t in said(h, x, "event") if "No progress" in t]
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
    (chat.folder / "steps.log").write_text("review-1: started\n")
    h.builds.look()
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


# ---------------------------------------------------------------- the line and the messages


def test_the_line_has_the_step_in_plain_words_and_its_minutes():
    def line(lines, before=None, waits="", at=1000, now=1000):
        return build_line.update(before or {}, lines, at, builds.words, waits, now)

    first = line([])
    assert first["line"] == "The build starts, 0 min"
    one = line(["impl-1: started"], first)
    assert one["line"] == "Building, 0 min" and line(["impl-1: started"], one, now=1250)["line"] == "Building, 4 min"
    assert line(["impl-2b: started"])["line"] == "Fixing, 0 min"
    two = ["impl-1: started", "impl-1: done", "security-1: started", "review-1: first the checks of the repo run"]
    assert line(two)["line"] == "Review 1: checks of the repo, 0 min"
    two += ["review-1: started", "security-1: clean"]
    assert line(two)["line"] == "Review 1, 0 min"
    assert line([*two[:3], "review-1: started", "review-1: clean"])["line"] == "Security review, 0 min"
    assert line([*two, "review-1: clean", "PR 9: waiting for its checks"], at=1000, now=1600)["line"] == "Waits for the checks of GitHub, 10 min"
    tests = line(["impl-1: started"], one, build_wait.RUN, now=1300)
    assert tests["line"] == "Tests run, 0 min" and line(["impl-1: started"], tests, build_wait.RUN, now=1540)["line"] == "Tests run, 4 min"
    assert line(["impl-1: started"], tests, now=1600)["line"] == "Building, 10 min"


@pytest.mark.parametrize("command, test", [
    ("/usr/bin/python3 -m pytest -q", True), ("/x/Python.app/Contents/MacOS/Python /x/.venv/bin/pytest -q", True), ("node /x/node_modules/.bin/vitest run", True), ("npm run test", True), ("cargo test", True),
    ("/bin/zsh -c lockf -k /tmp/a.lock pytest", False), ("lockf -k /tmp/a.lock pytest", False), ("python3 /x/skills/shipit/work.py", False), ("claude -p --model opus", False)])
def test_only_a_test_program_counts_as_a_test_run(command, test):
    assert build_wait.is_test(command) is test


def test_a_build_that_waits_for_the_test_lock_says_who_has_it():
    wait = "lockf -k -t 600 /tmp/a.lock pytest SECRET"
    table = {10: (1, "work.py"), 11: (10, wait), 20: (1, "work.py"), 21: (20, "/usr/bin/lockf -k /tmp/a.lock pytest"), 22: (21, "python3 -m pytest")}
    assert build_wait.of(table, 10, [20]) == "Waits for the tests of another chat" and build_wait.of(table, 20, [10]) == "Tests run"
    assert build_wait.of(table, 10, []) == "Waits for other tests"  # the lock is not of a build
    assert build_wait.of({**table, 21: (20, "flock /tmp/b.lock pytest")}, 10, [20]) == "Waits for other tests"
    assert build_wait.of({10: (1, "work.py"), 11: (10, "claude -p")}, 10, []) == ""
    assert build_line.update({}, [], 0, builds.words, build_wait.of(table, 10, [20]), 0)["line"] == "Waits for the tests of another chat, 0 min"


def steps(chat, *lines):
    """New lines of the build, at the time of the clock of builds.py."""
    log = chat.folder / "steps.log"
    with log.open("a") as f:
        f.writelines(f"{x}\n" for x in lines)
    os.utime(log, (builds.time.time(),) * 2)


@pytest.fixture
def later(monkeypatch):
    """later(h, minutes): the clock of builds.py goes on, and the app looks."""
    ahead = [0]
    monkeypatch.setattr(builds, "time", SimpleNamespace(time=lambda: time.time() + ahead[0], sleep=time.sleep))

    def go(h, minutes=16):
        ahead[0] += minutes * 60
        h.builds.look()
    return go


def started(h, x):  # noqa: F811
    h.builds.start(x, TASK)
    until(lambda: (h.builds.look(), h.builds.of(x)["shown"])[1])


def again(h, w, tmp_path):  # noqa: F811
    """The app, started again."""
    h.chats.stop()
    new = app.Home(make(tmp_path / "home"), w.root)
    new.repos = h.repos
    return new


def close(new):
    new.chats.stop()
    new.server.server_close()


def stop_build(h, x):  # noqa: F811
    pid = h.builds.of(x)["pid"]
    h.post("interrupt", {"chat": x})
    os.kill(pid, 9)
    ended(h, x)


def test_the_message_of_the_first_review_comes_one_time_for_each_build(h, w, chat, tmp_path):  # noqa: F811
    x = chat(sleep=30)
    started(h, x)
    steps(chat, "impl-1: done", "review-1: first the checks of the repo run", "review-1: started")
    h.builds.look()
    h.builds.look()
    assert said(h, x, "event") == [build_news.REVIEW]
    new = again(h, w, tmp_path)
    try:
        steps(chat, "review-1: started")
        new.builds.look()
        assert said(new, x, "event") == [build_news.REVIEW]
        stop_build(new, x)
        (chat.folder / "starts").unlink(missing_ok=True)  # the false build sleeps only in its first start
        chat(sleep=30)
        new.builds.start(x)  # continue: the same build
        steps(chat, "review-1: started")
        new.builds.look()
        assert said(new, x, "event").count(build_news.REVIEW) == 1
        stop_build(new, x)
        (chat.folder / "starts").unlink(missing_ok=True)  # the stop can end a build before it writes this file
        chat(sleep=30)
        new.builds.start(x, TASK)  # a new build
        steps(chat, "review-1: started")
        new.builds.look()
        assert said(new, x, "event").count(build_news.REVIEW) == 2
        stop_build(new, x)
    finally:
        close(new)


def test_no_progress_for_15_minutes_gives_one_message_for_each_stop(h, w, chat, later, tmp_path, monkeypatch):  # noqa: F811
    x = chat(sleep=30)
    started(h, x)
    later(h, 14)
    assert said(h, x, "event") == []
    later(h, 2)
    later(h)
    none = "No progress for 15 minutes."
    assert said(h, x, "event") == [none]
    new = again(h, w, tmp_path)
    try:
        later(new)
        assert said(new, x, "event") == [none]
        steps(chat, "PR 9: waiting for its checks")  # new progress, then a new stop with a known reason
        new.builds.look()
        later(new)
        assert said(new, x, "event") == [none, f"{none} The build waits for the checks of GitHub."]
        later(new, 1)
        action = {"at": builds.time.time()}  # a new action of an agent allows one new message
        monkeypatch.setattr(build_news, "newest", lambda *a: [action])
        later(new, 0)
        later(new)
        later(new)
        assert len(said(new, x, "event")) == 3
        stop_build(new, x)
    finally:
        close(new)


def test_new_actions_of_a_codex_session_that_started_before_are_progress(h, chat, later):  # noqa: F811
    x = chat(sleep=30)
    started(h, x)
    start, events = (chat.folder / f"session-impl-1{end}" for end in ("-start.json", "-events.jsonl"))
    start.write_text(json.dumps({"provider": "codex", "model": "gpt-b"}))
    os.utime(start, (time.time() - 3600,) * 2)  # one long session: it started before the last progress
    events.write_text(json.dumps({"type": "item.started", "item": {"id": "1", "type": "command_execution", "command": "ls"}}) + "\n")
    os.utime(events, (h.builds.of(x)["moved"] + 60,) * 2)
    later(h)
    assert said(h, x, "event") == []
    later(h)  # no new action since then
    assert said(h, x, "event") == ["No progress for 15 minutes."]
    stop_build(h, x)


def test_a_new_commit_is_progress(h, chat):  # noqa: F811
    x = chat()
    folder = h.chats.all[x]["cwd"]
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "new", "--allow-empty"], cwd=folder, check=True)  # the computer can have no git identity
    assert build_news.progress_since(folder, 100, h.chats) > 100
    assert build_news.progress_since(folder, time.time() + 60, h.chats) > time.time()


def test_a_stopped_build_gets_no_new_message(h, chat, later):  # noqa: F811
    x = chat(sleep=30)
    started(h, x)
    h.post("interrupt", {"chat": x})
    steps(chat, "review-1: started")
    later(h)
    assert h.chats.about(x)["builds"] == "The build stops" and build_news.REVIEW not in said(h, x, "event") and not [t for t in said(h, x, "event") if "No progress" in t]
    os.kill(h.builds.of(x)["pid"], 9)
    ended(h, x)


def test_a_normal_build_writes_no_other_message_and_no_command_text(h, chat, monkeypatch):  # noqa: F811
    x = chat(sleep=30)
    started(h, x)
    monkeypatch.setattr(build_wait, "processes", lambda: {h.builds.of(x)["pid"]: (1, "work.py"), 2: (h.builds.of(x)["pid"], "lockf /tmp/a.lock pytest --token=hidden /Users/me/x")})
    lines = []
    for text in ("impl-1: started", "warning, IMPLEMENTME.md is not in the fixed form: /Users/me/x", "impl-1: done", "security-1: started", "review-1: started", "security-1: clean", "review-1: clean", "PR 9: waiting for its checks"):
        steps(chat, text)
        h.builds.look()
        lines.append(h.chats.about(x)["builds"])
    shown = "\n".join([*lines, *said(h, x, "event")])
    assert said(h, x, "event") == [build_news.REVIEW, "Security review: no problem found.", "Review 1: no problem found."] and not any(part in shown for part in ("lockf", "pytest", "/", "token", "IMPLEMENTME"))
    os.kill(h.builds.of(x)["pid"], 9)
    h.chats.update(x, build={**h.builds.of(x), "stopped": True})
    ended(h, x)


def test_each_major_step_gives_one_entry_and_the_step_of_the_line_stays(h, chat):  # noqa: F811
    x = chat(sleep=30)
    started(h, x)
    lines = ["impl-1: done", "review-1: first the checks of the repo run", "security-1: started", "review-1: the checks of the repo failed", "review-1: started",
             "security-1: findings", "security-1: findings", "review-1: clean", "impl-2: started", "review-2: the checks of the repo pass", "review-2: findings", "review-3: findings", "review-3: andon"]
    for line in lines:
        steps(chat, line)
        h.builds.look()
    steps(chat, *lines)  # the same lines again, as after `continue`
    h.builds.look()
    assert said(h, x, "event") == [build_news.REVIEW, "The checks of the repo failed.", "Security review: problems found.", "Review 1: no problem found.", "The checks of the repo passed.", "Review 2: problems found."]
    assert build_line.step(["review-1: started", "review-1: the checks of the repo pass"], builds.words) == "Review 1"
    stop_build(h, x)


@pytest.mark.parametrize("checks, said_", [("checks: pass", ["The checks of GitHub passed."]), ("checks: failed: ci https://x", ["The checks of GitHub failed."]), ("checks: none (repo has no CI)", [])])
def test_the_checks_of_github_give_one_entry_before_the_end_message(h, chat, checks, said_):  # noqa: F811
    x = chat()
    h.builds.tell(x, {"state": "pr", "checks": checks})
    assert said(h, x, "event") == [*said_, "[shipit] The build is ready."]


def end_it(monkeypatch, pid):
    """The false program has no lock, so the stop ends it here."""
    def stop_run(path):
        with suppress(ProcessLookupError):
            os.kill(pid, 9)
    monkeypatch.setattr(builds, "stop_run", stop_run)


def stop_chat(h, *words, key=None):  # noqa: F811
    return act(h, "stop-chat", *words, key=key or h.doors.lead)


def test_stop_chat_stops_the_build_and_then_gives_the_text(h, w, chat, monkeypatch):  # noqa: F811
    x = chat(sleep=30)
    h.builds.start(x, TASK)
    until((chat.folder / "starts").exists)
    pid = h.builds.of(x)["pid"]
    end_it(monkeypatch, pid)
    r = stop_chat(h, x, "do the small one")
    assert r.returncode == 0 and "Stopped: the build." in r.stdout and "starts now" in r.stdout and not h.builds.of(x)
    got = until(lambda: [t for t in said(h, x) if "do the small one" in t])[0]
    assert "[lead agent]" in got and '"state": "paused"' in got
    roles = [(e["role"], e["text"]) for e in h.chats.entries(x)]
    assert roles.index(("lead", "do the small one")) > next(n for n, (_, t) in enumerate(roles) if "The build stopped" in t)
    chat()
    h.builds.start(x, TASK)  # at once


@pytest.mark.parametrize("words", [[], ["go on"]])
def test_stop_chat_stops_an_agent_with_no_build(h, chat, words):
    x = chat()
    h.post("send", {"chat": x, "text": "WAIT"})
    r = stop_chat(h, x, *words)
    assert r.returncode == 0 and "Stopped: the agent." in r.stdout and not said(h, x, "note")
    if words:
        assert until(lambda: [t for t in said(h, x) if t.endswith("go on")])
    else:
        assert not h.chats.about(x)["busy"] and not said(h, x, "lead")


def test_stop_chat_names_the_build_and_the_agent(h, chat, monkeypatch):
    x = chat(sleep=30)
    h.builds.start(x, TASK)
    pid = h.builds.of(x)["pid"]
    end_it(monkeypatch, pid)
    h.post("send", {"chat": x, "text": "WAIT"})
    assert "Stopped: the build and the agent." in stop_chat(h, x).stdout


@pytest.mark.parametrize("words", [[], ["go on"]])
def test_stop_chat_when_nothing_runs(h, chat, words):
    x = chat()
    r = stop_chat(h, x, *words)
    assert r.returncode == 0 and "Nothing ran" in r.stdout
    if words:
        assert until(lambda: [t for t in said(h, x) if t.endswith("go on")])
    else:
        assert not said(h, x, "lead")


def test_stop_chat_does_not_send_the_text_when_the_stop_does_not_finish(h, chat, monkeypatch):
    x = chat()
    h.post("send", {"chat": x, "text": "WAIT"})
    monkeypatch.setattr(h.chats.live[x]["client"], "interrupt", lambda: None)
    monkeypatch.setattr(app, "STOP_WAIT", 0.5)
    r = stop_chat(h, x, "go on")
    assert r.returncode == 1 and "not finished" in r.stderr and "not sent" in r.stderr and not said(h, x, "lead")


def test_stop_chat_stops_a_build_that_waits_for_a_usage_limit(h, chat):  # noqa: F811
    x = chat(limits=1)
    h.builds.start(x, TASK)
    until(lambda: (h.builds.look(), "usage limit" in h.chats.about(x)["builds"])[1])
    r = stop_chat(h, x)
    assert r.returncode == 0 and r.stdout.strip() == "Stopped: the build." and not h.builds.of(x)
    assert "The build stopped" in said(h, x, "event")[-1]


@pytest.mark.parametrize("words", [[], ["go on"]])
def test_stop_chat_says_when_the_build_ended_by_itself(h, chat, words):
    x = chat()
    h.builds.start(x, TASK)
    build = h.builds.of(x)
    until(lambda: not h.builds.runs(x, build))  # the app did not look yet
    before = len(said(h, x))
    r = stop_chat(h, x, *words)
    assert r.returncode == 0 and "ended by itself" in r.stdout and "The build is ready" in r.stdout and "pull/9" in r.stdout
    assert "Stopped:" not in r.stdout and not h.builds.of(x) and "[shipit] The build is ready." in said(h, x, "event")
    if words:
        assert '"state": "pr"' in until(lambda: [t for t in said(h, x) if "go on" in t])[0]
    else:
        assert not h.chats.about(x)["busy"] and len(said(h, x)) == before and '"state": "pr"' in h.chats.all[x]["facts"]


def test_stop_chat_keeps_its_time_limit_when_the_builds_are_busy(h, chat, monkeypatch):
    x = chat()
    monkeypatch.setattr(app, "STOP_WAIT", 0.5)
    taken, free = threading.Event(), threading.Event()

    def hold():  # as the look at a dead build of another chat does
        with h.builds.lock:
            taken.set()
            free.wait(30)
    other = threading.Thread(target=hold)
    other.start()
    taken.wait(5)
    start = time.monotonic()
    r = stop_chat(h, x, "late text")
    took = time.monotonic() - start
    free.set()
    other.join()
    assert r.returncode == 1 and "not sent" in r.stderr and took < 10 and not said(h, x, "lead")


@pytest.mark.parametrize("who", ["this chat", "item chat", "shared"])
def test_only_the_lead_agent_stops_a_chat(h, chat, who):
    x = chat(sleep=30)
    h.builds.start(x, TASK)
    key = {"this chat": h.doors.key(x), "item chat": h.doors.key("app:T-1"), "shared": h.doors.agent}[who]
    r = stop_chat(h, x, key=key)
    assert r.returncode == 1 and "Only the lead agent" in r.stderr and not h.builds.of(x).get("stopped")
    os.kill(h.builds.of(x)["pid"], 9)


@pytest.mark.parametrize("words, problem", [(["lead"], "your own chat"), (["app:T-99"], "No chat app:T-99"), (["", "  "], "no text")])
def test_a_wrong_stop_chat_stops_nothing(h, chat, words, problem):
    x = chat(sleep=30)
    h.builds.start(x, TASK)
    h.post("send", {"chat": x, "text": "WAIT"})
    r = stop_chat(h, words[0] or x, *words[1:])
    assert r.returncode == 1 and problem in r.stderr and not h.builds.of(x).get("stopped") and h.chats.about(x)["busy"]
    os.kill(h.builds.of(x)["pid"], 9)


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
