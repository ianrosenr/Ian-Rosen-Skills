"""The question sessions of shipit home (home/question_sessions.py). Run: uv run --with pytest pytest tests/test_question_sessions.py"""
import json
import subprocess
from pathlib import Path

import pytest

import home_world
from test_home import git, h, lists, needs_node, on_github, said, until, w  # noqa: F401

import actions  # noqa: E402
import ahead  # noqa: E402
import ship  # noqa: E402
import waiting  # noqa: E402

PLAN = home_world.PLAN + """### Chunk 2: Search | status: draft
- [ ] Grill session
- [ ] Architecture session
### Chunk 3: Sync | status: draft
- [ ] Grill session
"""
ASKED = PLAN.replace("- [ ] Grill session\n- [ ] Arch", "- [x] Grill session\n- [ ] Arch", 1)
DONE = ASKED.replace("- [ ] Architecture session", "- [x] Architecture session")
READY = DONE.replace("Search | status: draft", "Search | status: ready")


def plan(w, h, text):
    (w.app / "plan.md").write_text(text)
    h.look()
    return next(x for x in h.state if x["name"] == "app")["session"]


def click(h, row):
    return h.post("session", {"repo": row["repo"], "n": row["n"], "next": row["next"]})["chat"]


def rests(h, chat):
    until(lambda: said(h, chat) and not h.chats.about(chat)["busy"])


def test_a_session_waits_for_the_click_and_a_second_click_starts_no_second_one(h, w):
    row = plan(w, h, PLAN)
    assert (row["n"], row["next"], row["title"], row["chat"]) == (2, "grill", "Answer questions: Search", "")
    assert not w.calls("claude") and "a question session in app: /irs:grill chunk 2" in h.agent("state", [])
    chat = click(h, row)
    rests(h, chat)
    call = w.calls("claude")[0]
    assert said(h, chat, "owner") == ["/irs:grill chunk 2"] and call["role"] == "grill" and call["cwd"] == str(w.app)
    assert call["claude"][call["claude"].index("--model") + 1] == "opus" and "--append-system-prompt-file" not in call["claude"]
    assert click(h, row) == chat and len(said(h, chat, "owner")) == 1 and plan(w, h, PLAN)["chat"] == chat
    h.post("remove", {"chat": chat})
    assert plan(w, h, PLAN)["chat"] == "" and click(h, row) != chat


def test_a_terminal_window_with_the_sessions_stops_the_click(h, w):
    row = plan(w, h, PLAN)
    held = ahead.lock(w.app)
    with pytest.raises(ValueError, match="Continue there"):
        click(h, row)
    held.close()
    assert not w.calls("claude")


def test_the_next_session_is_a_new_row_that_does_not_start(h, w):
    chat = click(h, plan(w, h, PLAN))
    rests(h, chat)
    assert plan(w, h, PLAN)["chat"] == chat  # the turn ended, but the plan is at the same step
    row = plan(w, h, ASKED)
    assert (row["next"], row["chat"]) == ("architecture", "") and len(w.calls("claude")) == 1
    again = plan(w, h, PLAN)  # the same step comes back
    assert again["chat"] == "" and click(h, again) != chat


def test_no_new_row_while_the_session_chat_works(h, w):
    chat = click(h, plan(w, h, PLAN))
    rests(h, chat)
    h.post("send", {"chat": chat, "text": "WAIT"})
    row = plan(w, h, ASKED)
    assert (row["next"], row["chat"]) == ("grill", chat)


def with_plan_branch(w, tmp_path, h):
    (w.app / "plan.md").write_text(DONE)
    hub = on_github(w, tmp_path)
    git(w.app, "checkout", "-qb", "plan-chunk-2")
    (w.app / "plan.md").write_text(READY)
    git(w.app, "commit", "-qam", "Plan: chunk 2 ready")
    git(w.app, "checkout", "-q", "main")
    return hub


def follow(h, fresh=False):
    h.sessions.follow(h.repos["app"], fresh)
    until(lambda: not h.sessions.running)


def test_a_plan_branch_is_merged_and_the_next_session_shows(h, w, tmp_path, monkeypatch):
    hub, merged = with_plan_branch(w, tmp_path, h), []
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda n, cwd: (merged.append(n), git(w.app, "push", "-q", str(hub), "plan-chunk-2:main"), (True, "#9"))[-1])
    assert plan(w, h, DONE) is None  # no row while the branch is there
    follow(h)
    h.look()
    row = next(x for x in h.state if x["name"] == "app")["session"]
    assert merged == [2] and (row["n"], row["next"], row["chat"]) == (3, "grill", "") and not w.calls("claude")


def test_one_merge_for_each_branch_head_and_a_merge_of_the_owner_counts(h, w, tmp_path, monkeypatch):
    hub, tries = with_plan_branch(w, tmp_path, h), []
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda n, cwd: (tries.append(n), (False, "#9: a check failed"))[1])
    follow(h)
    follow(h, fresh=True)
    assert tries == [2] and "a check failed" in h.chats.entries("lead")[-1]["text"] and plan(w, h, DONE) is None
    git(w.app, "push", "-q", str(hub), "plan-chunk-2:main")  # the owner merges it
    follow(h, fresh=True)
    assert tries == [2] and plan(w, h, (w.app / "plan.md").read_text())["n"] == 3


def test_a_problem_with_main_is_told_one_time_and_the_merge_comes_after_it(h, w, tmp_path, monkeypatch):
    with_plan_branch(w, tmp_path, h)
    problems, tries = ["no network", "no network", ""], []
    monkeypatch.setattr(ahead, "update_main", lambda folder: problems.pop(0) if problems else "")
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda n, cwd: (tries.append(n), (False, "#9: a check failed"))[1])
    follow(h)
    follow(h)  # no refresh: it waits
    follow(h, fresh=True)
    assert not tries and sum("no network" in e["text"] for e in h.chats.entries("lead")) == 1
    follow(h, fresh=True)
    assert tries == [2]


def test_a_session_chat_that_works_stops_the_merge(h, w, tmp_path, monkeypatch):
    chat = click(h, plan(w, h, DONE))
    rests(h, chat)
    h.post("send", {"chat": chat, "text": "WAIT"})
    with_plan_branch(w, tmp_path, h)
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda *_: pytest.fail("no merge now"))
    follow(h, fresh=True)


@pytest.mark.parametrize("app", [True, False])
def test_only_a_run_of_the_app_opens_no_window(tmp_path, monkeypatch, app):
    calls = []

    class Quiet:
        note = show = start = stop = lambda *_: None

    def run_wave(show, started):
        started(tmp_path / "stop")
        raise ship.Stop("end of the test")

    monkeypatch.setattr(ship, "Board", Quiet)
    monkeypatch.setattr(ship, "run_wave", run_wave)
    monkeypatch.setattr(ship.ctrl_c, "catch", lambda first: None)
    monkeypatch.setattr(ship.subprocess, "run", lambda cmd, **_: (calls.append(cmd), subprocess.CompletedProcess(cmd, 0, "", ""))[1])
    monkeypatch.delenv("IRS_HOME_RUN", raising=False)
    if app:
        monkeypatch.setenv("IRS_HOME_RUN", "1")
    with pytest.raises(ship.Stop):
        ship.wave(tmp_path, tmp_path)
    assert Path(calls[0][1]).name == "ahead.py" and calls[0][2:] == ([] if app else ["--open"])


def test_the_app_marks_its_runs(h, w, tmp_path, monkeypatch):
    script = tmp_path / "roles.py"
    script.write_text("import os\nprint('marked', os.environ.get('IRS_HOME_RUN'))\n")
    monkeypatch.setattr(actions, "ROLES", script)
    h.runs.start(h.repos["app"])
    until(lambda: not h.runs.active())
    assert (h.runs.folder / "app.log").read_text() == "marked 1\n"


@needs_node
def test_a_card_with_questions_and_a_session_chat_show_only_in_question_sessions(h, w):
    session = plan(w, h, PLAN)
    chat = click(h, session)
    rests(h, chat)
    session = plan(w, h, PLAN)
    cards = [c for r in h.state for c in r["cards"]]
    ids = lambda busy, question: [{**h.chats.about(chat), "busy": busy, "question": question},
                                  {**h.chats.about(chat), "id": "app:T-2:questions", "repo": "app", "item": "T-2", "busy": busy, "question": question}]
    for busy, question in ((True, False), (False, True)):
        chats = ids(busy, question)
        found = lists(h, chats, with_working=True, sessions=[session])
        assert found["Question sessions"] == ["app:T-2", chat] and not found.get("Questions") and not found["Working"]
        assert not waiting.chats_alone(cards, chats, [session])


@needs_node
@pytest.mark.parametrize("item, calls", [
    ({"card": {"id": "app:T-2"}}, [["questions", {"card": "app:T-2"}], {"card": "app:T-2", "chat": "new"}]),
    ({"session": {"repo": "app", "n": 2, "next": "grill"}}, [["session", {"repo": "app", "n": 2, "next": "grill"}], {"chat": "new"}])])
def test_the_check_mark_starts_the_session_and_opens_its_chat(item, calls):
    source = (home_world.ROOT / "home" / "web" / "app.js").read_text()
    function = source[source.index("async function startSession("):].split("\n}\n")[0] + "\n}"
    code = (f"const calls = []; const ask = async (...a) => {{ calls.push(a); return {{chat: 'new'}}; }}; const openPane = async (x) => calls.push(x);"
            f"{function}; await startSession({json.dumps(item)}); console.log(JSON.stringify(calls))")
    r = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True)
    assert json.loads(r.stdout) == calls
