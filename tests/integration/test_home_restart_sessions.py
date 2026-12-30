"""shipit home and a new version: the planning sessions obey the queue, and what they keep survives the restart."""
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import home_world  # noqa: E402,F401 (it puts home/ on the path)
from session_helpers import click, required_plan  # noqa: E402
from test_home import app, codex_sent, git, h, said, until, use, w  # noqa: E402,F401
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


@pytest.mark.parametrize("first, second", [("codex", "claude"), ("claude", "codex")])
def test_a_queued_session_starts_its_skill_on_the_provider_that_gets_it(h, w, first, second):
    row = required_plan(w, h, PLAN)
    use(h, w, **{first: 10, second: 99})
    h.versions.pending = "new"
    chat = click(h, row)
    assert h.chats.about(chat)["provider"] == first and h.chats.about(chat)["queued"]
    w.gone.add(first)
    use(h, w, **{second: 10})
    h.versions.pending = ""
    h.chats.flush()
    rests(h, chat)
    assert h.chats.about(chat)["provider"] == second
    if second == "claude":
        assert said(h, chat)[-1].startswith("This session is about")
    else:
        assert codex_sent(w, "turn/start")[-1]["input"][0]["text"] == "Start grill. chunk 2"
        rules = codex_sent(w, "thread/start")[-1]["developerInstructions"]
        assert "Go on where the summary of the conversation says." not in rules


def test_no_plan_merge_starts_while_messages_wait_and_the_restart_waits_for_one_that_runs(h, w, tmp_path, monkeypatch):
    with_plan_branch(w, tmp_path, h)
    head = git(w.app, "rev-parse", "plan-chunk-2")
    w.set_prs([{"number": 9, "headRefName": "plan-chunk-2", "headRefOid": head, "files": [{"path": "plan.md"}], "isCrossRepository": False, "isDraft": False}])
    monkeypatch.setenv("MERGE_NO", "1")  # GitHub refuses the merge, so the branch stays

    def merges():
        return [c for c in w.calls("gh") if c[:2] == ["pr", "merge"]]

    h.versions.pending = "new"
    h.follow_plans(True)
    assert not merges() and not h.sessions.running
    h.sessions.running.add("app")
    assert "a merge of a plan PR" in restart.waits(h) and not restart.decide(h)
    h.sessions.running.clear()
    h.versions.pending = ""
    follow(h)
    assert len(merges()) == 1

    x = again(h, w, tmp_path)
    try:
        follow(x, fresh=True)
        assert len(merges()) == 1  # one time for each commit of the branch, also after a restart
    finally:
        close(x)


def test_a_problem_with_main_stays_after_a_restart(h, w, tmp_path):
    with_plan_branch(w, tmp_path, h)
    git(w.app, "remote", "set-url", "origin", str(tmp_path / "gone"))
    follow(h)
    problem = h.sessions.stuck["app"]
    x = again(h, w, tmp_path)
    try:
        follow(x, fresh=True)
        assert x.sessions.stuck == {"app": problem}
        assert len([e for e in x.chats.entries("lead") if problem in e["text"]]) == 1
    finally:
        close(x)


def test_a_failed_write_after_a_merge_does_not_keep_the_restart_waiting(h, w, tmp_path, monkeypatch):
    with_plan_branch(w, tmp_path, h)
    git(w.app, "remote", "set-url", "origin", str(tmp_path / "gone"))
    failed = []

    h.sessions.found.unlink(missing_ok=True)
    h.sessions.found.mkdir()
    monkeypatch.setattr(threading, "excepthook", lambda args: failed.append(args.exc_type))
    follow(h)
    until(lambda: failed)
    assert len(failed) == 1 and issubclass(failed[0], OSError) and "a merge of a plan PR" not in restart.waits(h)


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
