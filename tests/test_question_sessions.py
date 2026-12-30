"""The question sessions of shipit home (home/question_sessions.py). Run: uv run --with pytest pytest tests/test_question_sessions.py"""
import json
import subprocess
import threading
import time
from pathlib import Path

import pytest

import home_world
from test_home import git, h, lists, needs_node, on_github, said, until, w  # noqa: F401

import actions  # noqa: E402
import ahead  # noqa: E402
import home  # noqa: E402
import providers  # noqa: E402
import repos  # noqa: E402
import run_report  # noqa: E402
import session_rules  # noqa: E402
import ship  # noqa: E402
import waiting  # noqa: E402
import wave  # noqa: E402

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
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda n, cwd, head: (merged.append((n, ahead.lock(w.app))), git(w.app, "push", "-q", str(hub), "plan-chunk-2:main"), (True, "#9"))[-1])
    assert plan(w, h, DONE) is None  # no row while the branch is there
    follow(h)
    h.look()
    row = next(x for x in h.state if x["name"] == "app")["session"]
    assert merged == [(2, None)] and (row["n"], row["next"], row["chat"]) == (3, "grill", "") and not w.calls("claude")


def test_one_merge_for_each_branch_head_and_a_merge_of_the_owner_counts(h, w, tmp_path, monkeypatch):
    hub, tries = with_plan_branch(w, tmp_path, h), []
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda n, cwd, head: (tries.append(n), (False, "#9: a check failed"))[1])
    follow(h)
    follow(h, fresh=True)
    assert tries == [2] and "a check failed" in h.chats.entries("lead")[-1]["text"] and plan(w, h, DONE) is None
    assert "git branch -D plan-chunk-2" in h.chats.entries("lead")[-1]["text"]
    git(w.app, "push", "-q", str(hub), "plan-chunk-2:main")  # the owner merges it
    follow(h, fresh=True)
    assert tries == [2] and plan(w, h, (w.app / "plan.md").read_text())["n"] == 3


def test_a_problem_with_main_is_told_one_time_and_the_merge_comes_after_it(h, w, tmp_path, monkeypatch):
    with_plan_branch(w, tmp_path, h)
    problems, tries = ["no network", "no network", ""], []
    monkeypatch.setattr(ahead, "update_main", lambda folder: problems.pop(0) if problems else "")
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda n, cwd, head: (tries.append(n), (False, "#9: a check failed"))[1])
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
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda *_, **__: pytest.fail("no merge now"))
    follow(h, fresh=True)


@pytest.mark.parametrize("staged", [False, True])
def test_the_app_never_takes_the_owner_off_another_branch(h, w, tmp_path, monkeypatch, staged):
    hub = with_plan_branch(w, tmp_path, h)
    if staged:  # the plan is merged, and the old branch of the owner still shows the chunk as a draft
        git(w.app, "push", "-q", str(hub), "plan-chunk-2:main")
        git(w.app, "branch", "-qD", "plan-chunk-2")
        git(w.app, "fetch", "-q")
    git(w.app, "checkout", "-qb", "my-fix")
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda *_, **__: pytest.fail("no merge now"))
    follow(h, fresh=True)
    assert git(w.app, "branch", "--show-current").strip() == "my-fix" and not h.sessions.tried


def test_no_merge_while_a_terminal_window_has_the_sessions(h, w, tmp_path, monkeypatch):
    with_plan_branch(w, tmp_path, h)
    tries = []
    monkeypatch.setattr(ahead.plan_pr, "merge_chunk", lambda n, cwd, head: (tries.append(head), (False, "#9: a check failed"))[1])
    held = ahead.lock(w.app)
    follow(h, fresh=True)
    assert not tries and not h.sessions.tried
    held.close()
    follow(h, fresh=True)
    assert tries == [git(w.app, "rev-parse", "plan-chunk-2").strip()]


def test_a_terminal_starts_no_session_while_the_app_has_one(h, w):
    chat = click(h, plan(w, h, PLAN))
    rests(h, chat)
    plan(w, h, PLAN)
    assert ahead.lock(w.app) is None
    h.post("remove", {"chat": chat})
    plan(w, h, PLAN)
    assert ahead.lock(w.app)


def rules_of(call):
    args = call["claude"]
    return Path(args[args.index("--append-system-prompt-file") + 1]).read_text() if "--append-system-prompt-file" in args else ""


@pytest.mark.parametrize("text, skill", [(PLAN, "grill"), (ASKED, "architecture")])
def test_after_compact_a_session_chat_still_has_its_rules(h, w, text, skill):
    chat = click(h, plan(w, h, text))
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
    assert ("# A question session in shipit home" in rules) == (skill != "grill")


@pytest.mark.parametrize("text, role", [(PLAN, "grill"), (ASKED, "architecture"), (DONE, "ready")])
def test_only_architecture_and_ready_sessions_get_the_order_of_the_app(h, w, text, role):
    rests(h, click(h, plan(w, h, text)))
    rules = rules_of(w.calls("claude")[0])
    if role == "grill":
        assert not rules
        return
    assert rules.index("Tell me everything") < rules.index(f"ask.py --by {role}") < rules.index("one question") and "{skills}" not in rules


def test_two_fast_clicks_on_a_row_start_one_session(h, w):
    row, chats = plan(w, h, PLAN), []
    clicks = [threading.Thread(target=lambda: chats.append(click(h, row))) for _ in range(2)]
    for x in clicks:
        x.start()
    for x in clicks:
        x.join()
    rests(h, chats[0])
    assert chats[0] == chats[1] and said(h, chats[0], "owner") == ["/irs:grill chunk 2"]


def test_no_session_starts_while_the_owner_is_on_another_branch(h, w, tmp_path):
    on_github(w, tmp_path)
    row = plan(w, h, PLAN)
    git(w.app, "checkout", "-qb", "my-fix")
    with pytest.raises(ValueError, match="not on the branch main"):
        click(h, row)
    assert not w.calls("claude")


@needs_node
def test_before_the_click_an_item_with_questions_shows_no_question_text(h, w, tmp_path):
    tmp_path = tmp_path / ".dot.folder"  # a dot in the path does not end it
    tmp_path.mkdir()
    (tmp_path / "IMPLEMENTME.md").write_text("# T-2: x\n\n## Questions\n- Which files?\n  - all\n- When?\n\n## Learn\n- z\n")
    w.set_result(json.loads(json.dumps(home_world.RESULT).replace("/w/app-worktrees/T-2", str(tmp_path))))
    plan(w, h, PLAN)
    card = next(c for r in h.state for c in r["cards"] if c["item"] == "T-2")
    app, waits = ((home_world.ROOT / "home" / "web" / f).read_text() for f in ("app.js", "waiting.js"))
    cut = lambda source, start: source[source.index(start):].split("\n}\n")[0] + "\n}"
    code = (f"const h = (tag, props, ...kids) => kids; const inline = (x) => x, markdown = (x) => x, act = () => 0, s = {{repos: [{{name: 'app'}}]}};"
            f"{cut(waits, 'export function questionLine').removeprefix('export ')};{cut(app, 'function otherCard(')};"
            f"console.log(JSON.stringify(otherCard({json.dumps(card)}).flat(9).filter(Boolean)))")
    shown = json.loads(subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True).stdout)
    assert shown == ["2 open questions wait for you about “Delete old files”.", "Answer the questions", "Run shipit again"]


def test_two_clicks_at_once_send_the_questions_one_time(h, w, monkeypatch):
    card = {"id": "app:T-2", "repo": "app", "item": "T-2", "name": "Search", "questions": {"item": "T-2", "plan": "", "folder": str(w.app)}}
    monkeypatch.setattr(h, "find_card", lambda _: card)
    monkeypatch.setattr(home.plan_hand, "prepare", lambda *_: (time.sleep(0.3), ("home-chat", "", (), "Ask me."))[1])
    clicks = [threading.Thread(target=h.post, args=("questions", {"card": "app:T-2"})) for _ in range(2)]
    for t in clicks:
        t.start()
    for t in clicks:
        t.join()
    assert said(h, "app:T-2:questions", "owner") == ["Ask me."]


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


def test_a_branch_change_during_the_checks_stops_the_merge(h, w, tmp_path, monkeypatch):
    with_plan_branch(w, tmp_path, h)
    head, gh_calls = git(w.app, "rev-parse", "plan-chunk-2").strip(), []
    pr = {"number": 9, "headRefOid": head, "files": [{"path": "plan.md"}]}
    monkeypatch.setattr(ahead.plan_pr, "find", lambda *_: (pr, ""))
    monkeypatch.setattr(ahead.plan_pr, "wait_checks", lambda *_: (git(w.app, "checkout", "-q", "plan-chunk-2"), ("passed", []))[1])
    monkeypatch.setattr(ahead.plan_pr, "gh", lambda cwd, *args: (gh_calls.append(args), (0, ""))[1])
    follow(h)
    assert not gh_calls and not h.sessions.tried and git(w.app, "branch", "--show-current").strip() == "plan-chunk-2"


def test_an_older_branch_does_not_end_the_step_of_a_session_chat(h, w):
    for branch, text in (("main", ASKED), ("old-fix", PLAN)):
        if branch != "main":
            git(w.app, "checkout", "-qb", branch)
        (w.app / "plan.md").write_text(text)
        git(w.app, "add", "plan.md")
        git(w.app, "commit", "-qm", "plan")
    git(w.app, "checkout", "-q", "main")
    chat = click(h, plan(w, h, ASKED))
    rests(h, chat)
    git(w.app, "checkout", "-q", "old-fix")
    h.look()
    git(w.app, "checkout", "-q", "main")
    assert plan(w, h, ASKED)["chat"] == chat and ahead.lock(w.app) is None


def with_item(w, h, folder, state, detail):
    w.set_result({"repo": "me/app", "titles": {"T-2": "Delete old files"}, "items": [{"item": "T-2", "state": state, "detail": detail.format(folder)}]})
    plan(w, h, PLAN)
    return next((c for r in h.state for c in r["cards"] if c["item"] == "T-2"), None)


ASK = "answer the questions: run /irs:implementme T-2 in {}; then /irs:shipit in /w/app."


def test_new_questions_of_an_item_get_a_new_chat(h, w, tmp_path, monkeypatch):
    monkeypatch.setattr(home.plan_hand, "prepare", lambda *_: ("home-chat", "", (), "Ask me."))
    file, chat = tmp_path / "IMPLEMENTME.md", "app:T-2:questions"
    file.write_text("## Questions\n- Which files?\n")
    with_item(w, h, tmp_path, "needs you", ASK)
    h.post("questions", {"card": "app:T-2"})
    rests(h, chat)
    h.look()
    assert chat in h.chats.all  # the question is still open
    file.write_text("## Questions\n- none\n")
    h.look()
    assert not any(c["item"] == "T-2" for r in h.state for c in r["cards"]) and chat in h.chats.all
    file.write_text("## Questions\n- A new question?\n")
    h.look()
    assert chat not in h.chats.all
    h.post("questions", {"card": "app:T-2"})
    rests(h, chat)
    assert said(h, chat, "owner") == ["Ask me."]


@pytest.mark.parametrize("waits", ["busy", "asks", "question"])
def test_a_chat_that_goes_on_with_new_questions_stays(h, w, tmp_path, monkeypatch, waits):
    monkeypatch.setattr(home.plan_hand, "prepare", lambda *_: ("home-chat", "", (), "Ask me."))
    file, chat = tmp_path / "IMPLEMENTME.md", "app:T-2:questions"
    file.write_text("## Questions\n- Which files?\n")
    with_item(w, h, tmp_path, "needs you", ASK)
    h.post("questions", {"card": "app:T-2"})
    rests(h, chat)
    file.write_text("## Questions\n- none\n")
    h.look()
    listed = h.chats.list
    monkeypatch.setattr(h.chats, "list", lambda: [{**c, waits: True} if c["id"] == chat else c for c in listed()])
    file.write_text("## Questions\n- How old?\n")
    h.look()
    monkeypatch.setattr(h.chats, "list", listed)
    h.look()  # the turn ended with no question mark
    assert chat in h.chats.all


@pytest.mark.parametrize("detail", [
    ASK,
    run_report.next_step({"state": "andon", "mode": "build", "folder": "{}", "item": "T-2", "pr": None}),
    wave.build_line("T-2", {"state": "failing", "reason": "a test fails", "next": run_report.next_step({"state": "failing", "mode": "build", "folder": "{}", "item": "T-2", "pr": None})})["detail"]])
def test_each_text_of_shipit_gives_the_folder_of_the_item(detail):
    assert repos.ASKED.search(detail.format("/w/app-worktrees/T-2"))[3] == "/w/app-worktrees/T-2"


@pytest.mark.parametrize("state, questions, count", [("failing", "- none", None), ("failing", "- Which?", 1), ("andon", "- none", 1), ("needs you", "- Which?", 1)])
def test_a_card_has_questions_only_when_one_waits(h, w, tmp_path, state, questions, count):
    (tmp_path / "IMPLEMENTME.md").write_text(f"## Questions\n{questions}\n")
    card = with_item(w, h, tmp_path, state, "the reason. /irs:implementme T-2 in {}, then `/irs:shipit` there")
    assert (card["questions"] and card["questions"]["count"]) == count and card["detail"].startswith("the reason")


def test_the_session_for_a_question_of_a_build_has_the_order_of_the_app(h, w, monkeypatch):
    card = {"id": "app:T-2", "repo": "app", "item": "T-2", "name": "Search", "questions": {"item": "T-2", "plan": "", "folder": str(w.app)}}
    monkeypatch.setattr(h, "find_card", lambda _: card)
    monkeypatch.setattr(home.plan_hand, "prepare", lambda *_: ("planner-hand", "input", (), "Plan T-2."))
    h.post("questions", {"card": "app:T-2"})
    rests(h, "app:T-2:questions")
    rules = rules_of(w.calls("claude")[0])
    assert rules.index("Tell me everything") < rules.index("ask.py --by implementme") < rules.index("one question in each message") and "{skills}" not in rules


@pytest.mark.parametrize("provider", list(providers.PROVIDERS))
def test_the_agent_of_each_provider_gets_the_skill_of_its_session(provider):
    first, rules = session_rules.first_message(provider, "grill", "chunk 2"), session_rules.session_rules("grill", False, provider)
    body = (home_world.ROOT / "skills" / "grill" / "SKILL.md").read_text().split("\n---\n", 1)[-1].strip()
    if session_rules.loads_skills(provider):  # its program has the skill, and its command starts it
        assert first == "/irs:grill chunk 2" and not rules
    else:
        assert first == "Start grill. chunk 2" and body in rules
