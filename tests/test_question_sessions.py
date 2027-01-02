"""The planning sessions of shipit home (home/question_sessions.py). Run: uv run --with pytest pytest tests/test_question_sessions.py"""
import json
import subprocess
import threading
from contextlib import suppress
from pathlib import Path

import pytest

import home_world
from session_helpers import click, plan, required_plan
from home import Home
from test_home import git, h, lists, needs_node, on_github, said, until, w  # noqa: F401

import actions  # noqa: E402
import ahead  # noqa: E402
import holds  # noqa: E402
import providers  # noqa: E402
import question_sessions  # noqa: E402
import session_rules  # noqa: E402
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


def rests(h: Home, chat):
    until(lambda: said(h, chat) and not h.chats.about(chat)["busy"])


def test_a_session_waits_for_the_click_and_a_second_click_starts_no_second_one(h: Home, w):
    row = required_plan(w, h, PLAN)
    assert (row["n"], row["next"], row["title"], row["chat"]) == (2, "grill", "Answer questions: Search", "")
    assert not w.calls("claude") and "a planning session in app: /irs:grill chunk 2" in h.agent("state", [])
    chat = click(h, row)
    rests(h, chat)
    call = w.calls("claude")[0]
    assert said(h, chat, "owner") == ["/irs:grill chunk 2"] and call["role"] == "grill" and call["cwd"] == str(w.app)
    assert call["app_chat"] == "1"  # hooks/agent_guard.py blocks a merge there
    assert call["claude"][call["claude"].index("--model") + 1] == "opus" and "Tell me everything" not in rules_of(call)
    assert click(h, row) == chat and len(said(h, chat, "owner")) == 1 and required_plan(w, h, PLAN)["chat"] == chat
    h.post("remove", {"chat": chat})
    assert required_plan(w, h, PLAN)["chat"] == "" and click(h, row) != chat


def test_a_terminal_window_with_the_sessions_stops_the_click(h: Home, w):
    row = required_plan(w, h, PLAN)
    held = ahead.lock(w.app)
    with pytest.raises(ValueError, match="Continue there"):
        click(h, row)
    held.close()
    assert not w.calls("claude")


def test_the_next_session_is_a_new_row_that_does_not_start(h: Home, w):
    chat = click(h, required_plan(w, h, PLAN))
    rests(h, chat)
    assert required_plan(w, h, PLAN)["chat"] == chat  # the turn ended, but the plan is at the same step
    row = required_plan(w, h, ASKED)
    assert (row["next"], row["chat"]) == ("architecture", "") and len(w.calls("claude")) == 1
    again = required_plan(w, h, PLAN)  # the same step comes back
    assert again["chat"] == "" and click(h, again) != chat


def test_no_new_row_while_the_session_chat_works(h: Home, w):
    chat = click(h, required_plan(w, h, PLAN))
    rests(h, chat)
    h.post("send", {"chat": chat, "text": "WAIT"})
    row = required_plan(w, h, ASKED)
    assert (row["next"], row["chat"]) == ("grill", chat)


def with_plan_branch(w, tmp_path, h: Home):
    (w.app / "plan.md").write_text(DONE)
    hub = on_github(w, tmp_path)
    git(w.app, "checkout", "-qb", "plan-chunk-2")
    (w.app / "plan.md").write_text(READY)
    git(w.app, "commit", "-qam", "Plan: chunk 2 ready")
    git(w.app, "checkout", "-q", "main")
    return hub


def follow(h: Home, fresh=False):
    h.sessions.follow(h.repos["app"], fresh)
    until(lambda: not h.sessions.running)


def test_a_plan_branch_is_merged_and_the_next_session_shows(h: Home, w, tmp_path, monkeypatch):
    hub, merged = with_plan_branch(w, tmp_path, h), []
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda n, cwd, head: (merged.append((n, ahead.lock(w.app))), git(w.app, "push", "-q", str(hub), "plan-chunk-2:main"), (True, "#9"))[-1])  # type: ignore[func-returns-value]
    assert plan(w, h, DONE) is None  # no row while the branch is there
    follow(h)
    h.look()
    row = next(x for x in h.state if x["name"] == "app")["session"]
    assert row is not None
    assert merged == [(2, None)] and (row["n"], row["next"], row["chat"]) == (3, "grill", "") and not w.calls("claude")


def test_one_merge_for_each_branch_head_and_a_merge_of_the_owner_counts(h: Home, w, tmp_path, monkeypatch):
    hub, tries = with_plan_branch(w, tmp_path, h), []
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda n, cwd, head: (tries.append(n), (False, "#9: a check failed"))[1])  # type: ignore[func-returns-value]
    follow(h)
    follow(h, fresh=True)
    assert tries == [2] and "a check failed" in h.chats.entries("lead")[-1]["text"] and plan(w, h, DONE) is None
    assert "git branch -D plan-chunk-2" in h.chats.entries("lead")[-1]["text"]
    git(w.app, "push", "-q", str(hub), "plan-chunk-2:main")  # the owner merges it
    follow(h, fresh=True)
    assert tries == [2] and required_plan(w, h, (w.app / "plan.md").read_text())["n"] == 3


def test_a_held_plan_pr_is_merged_only_after_its_hold_ends(h: Home, w, tmp_path, monkeypatch):
    hub, gh_calls = with_plan_branch(w, tmp_path, h), []
    pr = {"number": 9, "headRefOid": git(w.app, "rev-parse", "plan-chunk-2").strip(), "files": [{"path": "plan.md"}]}

    def gh(cwd, *args):
        gh_calls.append(args)
        git(w.app, "push", "-q", str(hub), "plan-chunk-2:main")
        return 0, ""

    monkeypatch.setattr(ahead.plan_pr, "find", lambda *_: (pr, ""))
    monkeypatch.setattr(ahead.plan_pr, "wait_checks", lambda *_: ("passed", []))
    monkeypatch.setattr(ahead.plan_pr, "gh", gh)
    holds.save(h.repos["app"].common, [{"pr": 9, "reason": "It uses the old decision"}])
    follow(h)
    follow(h, fresh=True)
    notes = [e["text"] for e in h.chats.entries("lead") if "It uses the old decision" in e["text"]]
    assert not gh_calls and len(notes) == 1 and "Do not merge it" in notes[0] and "on GitHub" not in notes[0]
    holds.save(h.repos["app"].common, [])
    follow(h)
    assert [c[:3] for c in gh_calls] == [("pr", "merge", "9")] and required_plan(w, h, (w.app / "plan.md").read_text())["n"] == 3


def test_a_problem_with_main_is_told_one_time_and_the_merge_comes_after_it(h: Home, w, tmp_path, monkeypatch):
    with_plan_branch(w, tmp_path, h)
    problems, tries = ["no network", "no network", ""], []
    monkeypatch.setattr(ahead, "update_main", lambda folder: problems.pop(0) if problems else "")
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda n, cwd, head: (tries.append(n), (False, "#9: a check failed"))[1])  # type: ignore[func-returns-value]
    follow(h)
    follow(h)  # no refresh: it waits
    follow(h, fresh=True)
    assert not tries and sum("no network" in e["text"] for e in h.chats.entries("lead")) == 1
    follow(h, fresh=True)
    assert tries == [2]


def test_a_session_chat_that_works_stops_the_merge(h: Home, w, tmp_path, monkeypatch):
    chat = click(h, required_plan(w, h, DONE))
    rests(h, chat)
    h.post("send", {"chat": chat, "text": "WAIT"})
    with_plan_branch(w, tmp_path, h)
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda *_, **__: pytest.fail("no merge now"))
    follow(h, fresh=True)


@pytest.mark.parametrize("staged", [False, True])
def test_the_app_never_takes_the_owner_off_another_branch(h: Home, w, tmp_path, monkeypatch, staged):
    hub = with_plan_branch(w, tmp_path, h)
    if staged:  # the plan is merged, and the old branch of the owner still shows the chunk as a draft
        git(w.app, "push", "-q", str(hub), "plan-chunk-2:main")
        git(w.app, "branch", "-qD", "plan-chunk-2")
        git(w.app, "fetch", "-q")
    git(w.app, "checkout", "-qb", "my-fix")
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda *_, **__: pytest.fail("no merge now"))
    follow(h, fresh=True)
    assert git(w.app, "branch", "--show-current").strip() == "my-fix" and not h.sessions.tried


def test_no_merge_while_a_terminal_window_has_the_sessions(h: Home, w, tmp_path, monkeypatch):
    with_plan_branch(w, tmp_path, h)
    tries = []
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda n, cwd, head: (tries.append(head), (False, "#9: a check failed"))[1])  # type: ignore[func-returns-value]
    held = ahead.lock(w.app)
    follow(h, fresh=True)
    assert not tries and not h.sessions.tried
    held.close()
    follow(h, fresh=True)
    assert tries == [git(w.app, "rev-parse", "plan-chunk-2").strip()]


def test_a_terminal_starts_no_session_while_the_app_has_one(h: Home, w):
    chat = click(h, required_plan(w, h, PLAN))
    rests(h, chat)
    required_plan(w, h, PLAN)
    assert ahead.lock(w.app) is None
    h.post("remove", {"chat": chat})
    required_plan(w, h, PLAN)
    assert ahead.lock(w.app)


def rules_of(call):
    args = call["claude"]
    return Path(args[args.index("--append-system-prompt-file") + 1]).read_text() if "--append-system-prompt-file" in args else ""


@pytest.mark.parametrize("text, skill", [(PLAN, "grill"), (ASKED, "architecture"), (DONE, "ready")])
def test_after_compact_a_session_chat_still_has_its_rules(h: Home, w, monkeypatch: pytest.MonkeyPatch, text, skill):
    monkeypatch.setattr("chats.SETTLE", 0)  # the turn just ended, and no loop runs here to start a queued compaction
    chat = click(h, required_plan(w, h, text))
    rests(h, chat)
    h.chats.entry(chat, "agent", "x" * 9000)  # long enough to compact
    h.post("compact", {"chat": chat})
    until(lambda: any(e["role"] == "compact" for e in h.chats.entries(chat)) and not h.chats.about(chat)["busy"])
    if live := h.chats.live.pop(chat, None):
        live["client"].close()
    h.post("send", {"chat": chat, "text": "go on"})
    until(lambda: not h.chats.about(chat)["busy"])
    rules = rules_of(w.calls("claude")[-1])
    assert (home_world.ROOT / "skills" / skill / "SKILL.md").read_text().split("\n---\n", 1)[1].strip() in rules
    assert ("# A question session in shipit home" in rules) == (skill == "architecture")


@pytest.mark.parametrize("text, role", [(PLAN, "grill"), (ASKED, "architecture"), (DONE, "ready")])
def test_only_an_architecture_session_gets_the_order_of_the_app(h: Home, w, text, role):
    rests(h, click(h, required_plan(w, h, text)))
    rules = rules_of(w.calls("claude")[0])
    if role != "architecture":  # only the text about a message to the lead agent
        assert "A message to the lead agent" in rules and "Tell me everything" not in rules
        return
    assert rules.index("Tell me everything") < rules.index(f"ask.py --by {role}") < rules.index("one question") and "{skills}" not in rules


def test_two_fast_clicks_on_a_row_start_one_session(h: Home, w):
    row, chats = required_plan(w, h, PLAN), []
    clicks = [threading.Thread(target=lambda: chats.append(click(h, row))) for _ in range(2)]
    for x in clicks:
        x.start()
    for x in clicks:
        x.join()
    rests(h, chats[0])
    assert chats[0] == chats[1] and said(h, chats[0], "owner") == ["/irs:grill chunk 2"]


def test_no_session_starts_while_the_owner_is_on_another_branch(h: Home, w, tmp_path):
    on_github(w, tmp_path)
    row = required_plan(w, h, PLAN)
    git(w.app, "checkout", "-qb", "my-fix")
    with pytest.raises(ValueError, match="not on the branch main"):
        click(h, row)
    assert not w.calls("claude")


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
    monkeypatch.setattr(ship.subprocess, "run", lambda cmd, **_: (calls.append(cmd), subprocess.CompletedProcess(cmd, 0, "", ""))[1])  # type: ignore[func-returns-value]
    monkeypatch.delenv("IRS_HOME_RUN", raising=False)
    if app:
        monkeypatch.setenv("IRS_HOME_RUN", "1")
    with pytest.raises(ship.Stop):
        ship.wave(tmp_path, tmp_path)
    assert Path(calls[0][1]).name == "ahead.py" and calls[0][2:] == ([] if app else ["--open"])


def test_the_app_marks_its_runs(h: Home, w, tmp_path, monkeypatch):
    script = tmp_path / "roles.py"
    script.write_text("import os\nprint('marked', os.environ.get('IRS_HOME_RUN'))\n")
    monkeypatch.setattr(actions, "ROLES", script)
    h.runs.start(h.repos["app"])
    until(lambda: not h.runs.active())
    assert (h.runs.folder / "app.log").read_text() == "marked 1\n"


@needs_node
@pytest.mark.parametrize("text, part", [(PLAN, "Grill"), (ASKED, "Architecture"), (DONE, "Ready checks")])
def test_each_session_has_its_subsection_and_item_questions_stay_under_questions(h: Home, w, text, part):
    session = required_plan(w, h, text)
    cards = [c for r in h.state for c in r["cards"]]
    assert lists(h, [], sessions=[session])[part] == [""]  # the row of a session with no chat
    chat = click(h, session)
    rests(h, chat)
    session = required_plan(w, h, text)
    of_item = {**h.chats.about(chat), "id": "app:T-2:questions", "repo": "app", "item": "T-2", "busy": False, "question": True}
    for busy, question in ((True, False), (False, True)):
        chats = [{**h.chats.about(chat), "busy": busy, "question": question}, of_item]
        found = lists(h, chats, with_working=True, sessions=[session])
        assert found[part] == [chat] and found["Questions"] == ["app:T-2"] and not found["Working"]
        assert not waiting.chats_alone(cards, chats, [session])


@needs_node
def test_the_check_mark_starts_the_session_and_opens_its_chat():
    source = (home_world.ROOT / "home" / "web" / "app.js").read_text()
    function = source[source.index("async function startSession("):].split("\n}\n")[0] + "\n}"
    code = (f"const calls = []; const ask = async (...a) => {{ calls.push(a); return {{chat: 'new'}}; }}; const openPane = async (x) => calls.push(x);"
            f"{function}; await startSession({{repo: 'app', n: 2, next: 'grill'}}); console.log(JSON.stringify(calls))")
    r = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True)
    assert json.loads(r.stdout) == [["session", {"repo": "app", "n": 2, "next": "grill"}], {"chat": "new"}]


def ready_chats(h: Home):
    return [c for c, chat in h.chats.all.items() if chat.get("mode") and said(h, c, "owner")[:1] == ["/irs:ready chunk 2"]]


def reload(h: Home):
    """The sessions as a new start of the app has them: only what is on disk stays."""
    h.sessions = question_sessions.Sessions(h.chats, h.windows.tell, h.wake.set, h.sessions.file)


def test_ready_starts_by_itself_only_after_grill_and_architecture(h: Home, w):
    for text in (PLAN, ASKED):
        required_plan(w, h, text)
        h.start_ready()
    assert not w.calls("claude")
    required_plan(w, h, DONE)
    events: list[dict[str, str]] = []
    setattr(h.windows, "tell", events.append)
    h.start_ready()
    [chat] = ready_chats(h)
    rests(h, chat)
    assert required_plan(w, h, DONE)["chat"] == chat and w.calls("claude")[0]["role"] == "ready"
    assert not any("open" in e for e in events)  # the window keeps the chat of the owner
    assert h.chats.about(chat)["question"]  # the plan approval stays with the owner


def test_ready_starts_one_time_for_a_step(h: Home, w):
    required_plan(w, h, DONE)
    both = [threading.Thread(target=h.start_ready) for _ in range(2)]
    for x in both:
        x.start()
    for x in both:
        x.join()
    [chat] = ready_chats(h)
    rests(h, chat)
    reload(h)
    h.start_ready()
    assert ready_chats(h) == [chat] and click(h, required_plan(w, h, DONE)) == chat
    h.post("remove", {"chat": chat})  # End chat: the row has its check mark, and the app does not start it again
    reload(h)
    h.look()
    h.start_ready()
    assert not ready_chats(h) and required_plan(w, h, DONE)["chat"] == ""


def test_the_loop_of_the_app_starts_ready(h: Home, w, monkeypatch):
    end = threading.Event()

    def wait(_):
        if end.wait(0.01):
            raise SystemExit  # ends the thread of the loop

    required_plan(w, h, DONE)
    monkeypatch.setattr(h.wake, "wait", wait)

    def run():
        with suppress(SystemExit):
            h.watch()

    loop = threading.Thread(target=run, daemon=True)
    loop.start()
    try:
        until(lambda: ready_chats(h))
    finally:
        end.set()
        loop.join(10)
    rests(h, ready_chats(h)[0])


def test_stop_in_a_repo_stops_the_automatic_ready(h: Home, w):
    row = required_plan(w, h, DONE)
    h.post("stop_run", {"repo": "app"})
    h.start_ready()
    assert not w.calls("claude") and required_plan(w, h, DONE)["chat"] == ""
    (h.repos["app"].common / "shipit" / "wave-stop").unlink()  # as Build does
    h.start_ready()
    rests(h, ready_chats(h)[0])
    assert row["next"] == "ready"


@pytest.mark.parametrize("published", [False, True])  # True: origin/main already has the new plan, so there is no row
def test_no_session_starts_while_the_app_merges_the_plan(h: Home, w, tmp_path, monkeypatch, published):
    hub, gone, end = with_plan_branch(w, tmp_path, h), threading.Event(), threading.Event()

    def merge(n, cwd, head):  # as `gh pr merge --delete-branch`: the branch goes, and the merge is not done yet
        git(w.app, "branch", "-qD", "plan-chunk-2")
        if published:
            git(w.app, "push", "-q", str(hub), f"{head}:main")
            git(w.app, "fetch", "-q")
        gone.set()
        end.wait(10)
        git(w.app, "push", "-q", str(hub), f"{head}:main")
        return True, "#9"

    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", merge)
    h.sessions.follow(h.repos["app"], False)
    try:
        assert gone.wait(10)
        assert (plan(w, h, DONE) is None) == published
        h.start_ready()
        with pytest.raises(ValueError, match="does not wait" if published else "newest main"):
            h.post("session", {"repo": "app", "n": 2, "next": "ready"})
        assert not ready_chats(h) and not w.calls("claude")
    finally:
        end.set()
        until(lambda: not h.sessions.running)


def test_no_ready_starts_after_a_merge_that_did_not_get_main(h: Home, w, tmp_path, monkeypatch):
    hub = with_plan_branch(w, tmp_path, h)

    def merge(n, cwd, head):  # the PR merges and the branch goes, then the fetch fails
        git(w.app, "push", "-q", str(hub), "plan-chunk-2:main")
        git(w.app, "branch", "-qD", "plan-chunk-2")
        git(w.app, "remote", "set-url", "origin", str(tmp_path / "gone"))
        return True, "#9"

    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", merge)
    follow(h)
    h.look()
    h.start_ready()
    assert not ready_chats(h) and h.sessions.stuck
    git(w.app, "remote", "set-url", "origin", str(hub))
    follow(h)  # no refresh: it waits
    assert h.sessions.stuck
    follow(h, fresh=True)
    h.start_ready()
    assert not h.sessions.stuck and not ready_chats(h) and required_plan(w, h, (w.app / "plan.md").read_text())["n"] == 3


def test_ready_starts_again_when_the_step_comes_back(h: Home, w):
    required_plan(w, h, DONE)
    h.start_ready()
    [first] = ready_chats(h)
    rests(h, first)
    h.post("send", {"chat": first, "text": "not now"})  # its question has an answer
    until(lambda: not h.chats.about(first)["busy"] and not h.chats.about(first)["question"])
    required_plan(w, h, ASKED)
    required_plan(w, h, DONE)
    h.start_ready()
    assert len(ready_chats(h)) == 2


@pytest.mark.parametrize("stops", ["branch", "terminal"])
def test_ready_waits_for_main_and_for_the_terminal(h: Home, w, tmp_path, stops):
    on_github(w, tmp_path)
    required_plan(w, h, DONE)
    if stops == "branch":
        git(w.app, "checkout", "-qb", "my-fix")
    else:
        held = ahead.lock(w.app)
    h.start_ready()
    assert not w.calls("claude")
    if stops == "branch":
        git(w.app, "checkout", "-q", "main")
    else:
        held.close()
    h.start_ready()
    rests(h, ready_chats(h)[0])


def test_a_ready_that_cannot_start_tells_the_owner_one_time(h: Home, w, monkeypatch):
    def fail(*_):
        raise ValueError("no program")

    required_plan(w, h, DONE)
    monkeypatch.setattr(h.chats, "send", fail)
    h.start_ready()
    h.start_ready()
    notes = [e["text"] for e in h.chats.entries("lead") if "no program" in e["text"]]
    assert len(notes) == 1 and "Ready checks" in notes[0] and required_plan(w, h, DONE)["chat"] == ""


def test_a_branch_change_during_the_checks_stops_the_merge(h: Home, w, tmp_path, monkeypatch):
    with_plan_branch(w, tmp_path, h)
    head, gh_calls = git(w.app, "rev-parse", "plan-chunk-2").strip(), []
    pr = {"number": 9, "headRefOid": head, "files": [{"path": "plan.md"}]}
    monkeypatch.setattr(ahead.plan_pr, "find", lambda *_: (pr, ""))
    monkeypatch.setattr(ahead.plan_pr, "wait_checks", lambda *_: (git(w.app, "checkout", "-q", "plan-chunk-2"), ("passed", []))[1])
    monkeypatch.setattr(ahead.plan_pr, "gh", lambda cwd, *args: (gh_calls.append(args), (0, ""))[1])  # type: ignore[func-returns-value]
    follow(h)
    assert not gh_calls and not h.sessions.tried and git(w.app, "branch", "--show-current").strip() == "plan-chunk-2"


def test_an_older_branch_does_not_end_the_step_of_a_session_chat(h: Home, w):
    for branch, text in (("main", ASKED), ("old-fix", PLAN)):
        if branch != "main":
            git(w.app, "checkout", "-qb", branch)
        (w.app / "plan.md").write_text(text)
        git(w.app, "add", "plan.md")
        git(w.app, "commit", "-qm", "plan")
    git(w.app, "checkout", "-q", "main")
    chat = click(h, required_plan(w, h, ASKED))
    rests(h, chat)
    git(w.app, "checkout", "-q", "old-fix")
    h.look()
    git(w.app, "checkout", "-q", "main")
    assert required_plan(w, h, ASKED)["chat"] == chat and ahead.lock(w.app) is None


@pytest.mark.parametrize("provider", list(providers.PROVIDERS))
def test_the_agent_of_each_provider_gets_the_skill_of_its_session(provider):
    first, rules = session_rules.first_message(provider, "grill", "chunk 2"), session_rules.session_rules("grill", False, provider)
    body = (home_world.ROOT / "skills" / "grill" / "SKILL.md").read_text().split("\n---\n", 1)[-1].strip()
    if session_rules.loads_skills(provider):  # its program has the skill, and its command starts it
        assert first == "/irs:grill chunk 2" and not rules
    else:
        assert first == "Start grill. chunk 2" and body in rules
