"""shipit home and a new version: the planning sessions obey the queue, and what they keep survives the restart."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import home_world  # noqa: E402,F401 (it puts home/ on the path)
from session_helpers import click, required_plan  # noqa: E402
from test_home import app, git, h, said, until, w  # noqa: E402,F401
from test_question_sessions import DONE, PLAN, follow, rests, with_plan_branch  # noqa: E402

import ahead  # noqa: E402
import restart  # noqa: E402


def again(h, w, tmp_path):
    """The next start of the app, on the same folder. The process of the old one ends, and so do its locks."""
    h.chats.stop()
    for held in h.sessions.locks.values():
        held.close()
    return app.Home(tmp_path / "home", w.root)


def close(x):
    x.chats.stop()
    x.server.server_close()


def test_a_session_waits_in_the_queue_and_starts_one_time_after_the_restart(h, w, tmp_path):
    row = required_plan(w, h, PLAN)
    h.versions.pending = "new"
    chat = click(h, row)
    assert h.chats.about(chat)["queued"] and not w.calls("claude")
    assert required_plan(w, h, PLAN)["chat"] == chat and click(h, row) == chat
    h.chats.closing = True
    with pytest.raises(ValueError, match="starts again now"):
        click(h, row)

    x = again(h, w, tmp_path)
    try:
        assert required_plan(w, x, PLAN)["chat"] == chat
        x.chats.flush()
        rests(x, chat)
        assert said(x, chat, "owner") == ["/irs:grill chunk 2"] and len(w.calls("claude")) == 1 and ahead.lock(w.app) is None
    finally:
        close(x)


def test_no_plan_merge_starts_while_messages_wait_and_the_restart_waits_for_one_that_runs(h, w, tmp_path, monkeypatch):
    with_plan_branch(w, tmp_path, h)
    tries = []
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda n, cwd, head: (tries.append(n), (False, "#9: a check failed"))[1])
    h.versions.pending = "new"
    h.follow_plans(True)
    assert not tries and not h.sessions.running
    h.sessions.running.add("app")
    assert "a merge of a plan PR" in restart.waits(h) and not restart.decide(h)
    h.sessions.running.clear()
    h.versions.pending = ""
    follow(h)
    assert tries == [2]

    x = again(h, w, tmp_path)
    try:
        follow(x, fresh=True)
        assert tries == [2]  # one time for each commit of the branch, also after a restart
    finally:
        close(x)


def test_a_problem_with_main_stays_after_a_restart(h, w, tmp_path, monkeypatch):
    with_plan_branch(w, tmp_path, h)
    monkeypatch.setattr(ahead, "update_main", lambda _: "no network")
    follow(h)
    x = again(h, w, tmp_path)
    try:
        follow(x, fresh=True)
        assert x.sessions.stuck == {"app": "no network"}
        assert len([e for e in x.chats.entries("lead") if "no network" in e["text"]]) == 1
    finally:
        close(x)


def test_a_session_chat_of_another_version_gets_the_folder_of_its_skill_again(h, w, tmp_path):
    chat = click(h, required_plan(w, h, PLAN))
    rests(h, chat)
    h.chats.update(chat, root=str(tmp_path / "old-version"))
    x = again(h, w, tmp_path)
    try:
        x.post("send", {"chat": chat, "text": "go on"})
        until(lambda: len(said(x, chat)) == 2 and not x.chats.about(chat)["busy"])
        flags = w.calls("claude")[-1]["claude"]
        rules = Path(flags[flags.index("--append-system-prompt-file") + 1]).read_text()
        assert f"The folder of the skill is {app.HERE.parent / 'skills' / 'grill'}" in rules
    finally:
        close(x)
