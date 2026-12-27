"""Free tests of the app home/, with a false claude, codex and gh. Run: uv run --with pytest pytest tests/test_home.py"""
import http.client
import json
import shutil
import threading
import time

import pytest

import home_world
from home_world import PR, RESULT, URL, World

import accounts  # noqa: E402
import actions  # noqa: E402
import home as app  # noqa: E402
import repos  # noqa: E402
import run_lock  # noqa: E402
from chats import LEAD  # noqa: E402


@pytest.fixture
def w(tmp_path, monkeypatch):
    world = World(tmp_path)
    for k, v in world.env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(run_lock, "lock_path", lambda repo: tmp_path / "no.lock")
    monkeypatch.setattr(repos, "lock_path", lambda repo: tmp_path / "wave.lock")
    world.lock = tmp_path / "wave.lock"
    return world


@pytest.fixture
def h(w, tmp_path):
    x = app.Home(make(tmp_path / "home"), w.root)
    x.events = []
    tell = x.windows.tell
    x.chats.changed = lambda e: (x.events.append(e), tell(e))
    for r in x.repos.values():
        r.refresh()
    x.look()
    threading.Thread(target=x.server.serve_forever, daemon=True).start()
    yield x
    x.chats.stop()
    x.server.shutdown()
    x.server.server_close()


def make(folder):
    folder.mkdir(exist_ok=True)
    return folder


def until(test, seconds=10):
    end = time.time() + seconds
    while time.time() < end:
        if found := test():
            return found
        time.sleep(0.02)
    raise AssertionError("it did not happen")


def said(h, chat, role="agent"):
    return [e["text"] for e in h.chats.entries(chat) if e["role"] == role]


def cards(h):
    return {c["id"]: c for r in h.state for c in r["cards"]}


# ---------------------------------------------------------------- what waits for the owner


def test_each_item_that_waits_is_a_card(h):
    found = cards(h)
    assert set(found) == {"app:T-1", "app:T-2", "app:T-3"}
    pr = found["app:T-1"]
    assert pr["pr"]["sha"] == "abc123" and pr["pr"]["checks"] == "passed" and pr["check"] == "large: 433 changed code lines" and pr["url"] == URL
    assert found["app:T-2"]["questions"] == {"item": "T-2", "plan": "", "folder": "/w/app-worktrees/T-2"}
    assert found["app:T-3"]["state"] == "owner task"
    assert [r["item"] for r in h.state[0]["rows"]] == ["T-4"] and h.state[0]["rows"][0]["group"] == "next"


def test_a_pr_that_the_owner_merged_on_github_leaves_the_list(h, w):
    w.set_prs([])
    h.repos["app"].refresh()
    h.look()
    assert "app:T-1" not in cards(h)


def test_github_does_not_answer_so_the_card_stays(h, w):
    w.prs.write_text("no json")
    h.repos["app"].refresh()
    h.look()
    assert "app:T-1" in cards(h)


def test_an_open_pr_that_the_last_run_does_not_name_is_a_card_too(h, w):
    w.set_prs([PR, {**PR, "number": 9, "url": URL.replace("7", "9"), "headRefName": "plan-chunk-2", "title": "Plan: chunk 2"}, {**PR, "number": 10, "url": URL.replace("7", "10"), "headRefName": "my-branch"}])
    h.repos["app"].refresh()
    h.look()
    assert cards(h)["app:pr-9"]["state"] == "plan PR" and "app:pr-10" not in cards(h)


def test_a_repo_with_another_file_plan_is_not_a_shipit_repo(w):
    other = w.root / "other"
    (other / ".git").mkdir(parents=True)
    (other / "PLAN.md").write_text("x")
    assert [f.name for f in repos.find_repos(w.root)] == ["app"]


def test_the_log_of_the_run_that_goes_now_counts_and_older_lines_do_not():
    text = ("2026-12-27 01:00:00 -0500 T-1: failed: old\n2026-12-27 02:00:01 -0500 T-1: started: planning\n"
            "2026-12-27 02:00:02 -0500 T-2: needs you: line one\nline two: more\n2026-12-27 02:00:03 -0500 T-1: runs: review-1\n")
    states = repos.log_states(text, repos.seconds("2026-12-27 02:00 -0500"))
    assert states == {"T-1": ("runs", "review-1"), "T-2": ("needs you", "line one\nline two: more")}


def test_a_running_wave_shows_its_items_and_a_dead_one_does_not(h, w, monkeypatch):
    monkeypatch.setattr(repos, "running", lambda repo: {"pid": 1, "started": "2026-12-27 02:00 +0000"})
    (w.app / ".git" / "shipit" / "wave.log").write_text("2026-12-27 02:01:00 +0000 T-2: runs: impl-1\n2026-12-27 02:01:00 +0000 T-4: started: planning\n")
    h.look()
    assert h.state[0]["running"] and {r["item"]: r["word"] for r in h.state[0]["rows"]} == {"T-2": "building", "T-4": "planning"} and "app:T-2" not in cards(h)
    monkeypatch.undo()
    w.lock.write_text(json.dumps({"pid": 1, "started": "x"}))  # process 1 is not shipit
    monkeypatch.setattr(repos, "lock_path", lambda repo: w.lock)
    assert repos.running("me/app") is None


@pytest.mark.parametrize("rows, word", [([], "none"), ([{"status": "IN_PROGRESS", "conclusion": ""}], "running"), ([{"state": "PENDING"}], "running"), ([{"state": "SUCCESS"}], "passed"),
                                        ([{"status": "COMPLETED", "conclusion": "FAILURE"}, {"status": "IN_PROGRESS"}], "failed"), ([{"status": "COMPLETED", "conclusion": "SKIPPED"}], "passed")])
def test_the_checks_of_a_pr_are_one_word(rows, word):
    assert repos.checks({"statusCheckRollup": rows}) == word


# ---------------------------------------------------------------- the chats


def test_the_lead_agent_gets_the_state_one_time_and_answers(h, w):
    h.post("send", {"chat": LEAD, "text": "hello"})
    first = until(lambda: said(h, LEAD))[0]
    assert "<state>" in first and "app:T-1 Login page [PR]" in first and said(h, LEAD, "tool") == ["Bash: Look"] and said(h, LEAD, "owner") == ["hello"]
    assert "".join(e["text"] for e in h.events if e["type"] == "delta") == first
    until(lambda: not h.chats.about(LEAD)["busy"])
    h.post("send", {"chat": LEAD, "text": "again"})
    assert until(lambda: said(h, LEAD)[1:]) == ["You said: again"]
    start = w.calls("claude")[0]
    assert start["role"] == "home" and start["key"] is None and len(w.calls("claude")) == 1  # the login of the owner, never a key. One program for the conversation
    assert "Read,Bash,AskUserQuestion" in start["claude"] and "--session-id" in start["claude"]


def test_a_chat_continues_after_a_restart_of_the_app(h, w, tmp_path):
    h.post("send", {"chat": LEAD, "text": "hello"})
    until(lambda: said(h, LEAD) and not h.chats.about(LEAD)["busy"])
    h.chats.stop()
    again = app.Home(tmp_path / "home", w.root)
    again.look()
    again.post("send", {"chat": LEAD, "text": "more"})
    until(lambda: len(said(again, LEAD)) == 2)
    first, second = (c["claude"] for c in w.calls("claude"))
    assert second[second.index("--resume") + 1] == first[first.index("--session-id") + 1]
    again.chats.stop()
    again.server.server_close()


def test_an_item_has_its_own_chat_with_its_facts(h, w):
    chat = h.post("talk", {"card": "app:T-1"})["chat"]
    assert h.post("talk", {"card": "app:T-1"})["chat"] == chat != LEAD
    h.post("send", {"chat": chat, "text": "what is it?"})
    until(lambda: said(h, chat))
    assert not said(h, LEAD) and URL in h.chats.all[chat]["given"] and w.calls("claude")[0]["cwd"] == str(w.app.resolve())
    assert "what is it?" in h.agent("chat", [chat])  # the lead agent can read it


def test_a_question_waits_for_the_answer_of_the_owner(h):
    h.post("send", {"chat": LEAD, "text": "ASK"})
    ask = until(lambda: h.chats.about(LEAD)["asks"])[0]
    assert ask["questions"][0]["options"][1]["label"] == "Blue"
    h.post("answer", {"chat": LEAD, "ask": ask["id"], "reply": {"answers": {"Which color?": "Blue"}}})
    assert '"answers": {"Which color?": "Blue"}' in until(lambda: said(h, LEAD))[0] and not h.chats.about(LEAD)["asks"]
    with pytest.raises(ValueError):
        h.post("answer", {"chat": LEAD, "ask": ask["id"], "reply": {"allow": True}})


def test_the_open_questions_of_an_item_go_to_the_planning_agent(h, w, monkeypatch):
    monkeypatch.setattr(app.plan_hand, "prepare", lambda folder, words: ("planner-answer", f"file: {folder}", (), f"Ask me the questions of {words[0]}."))
    h.find_card("app:T-2")["questions"]["folder"] = str(w.app)
    chat = h.post("questions", {"card": "app:T-2"})["chat"]
    assert "Ask me the questions of T-2." in until(lambda: said(h, chat))[0] and w.calls("claude")[0]["role"] == "implementme"
    assert h.post("questions", {"card": "app:T-2"})["chat"] == chat and len(said(h, chat, "owner")) == 1
    with pytest.raises(ValueError):
        h.post("questions", {"card": "app:T-1"})


@pytest.mark.parametrize("allow, word", [(True, "allow"), (False, "deny")])
def test_a_command_runs_only_with_the_yes_of_the_owner(h, allow, word):
    h.post("send", {"chat": LEAD, "text": "RUN"})
    ask = until(lambda: h.chats.about(LEAD)["asks"])[0]
    assert ask["text"] == "rm x"
    h.post("answer", {"chat": LEAD, "ask": ask["id"], "reply": {"allow": allow}})
    assert f'"behavior": "{word}"' in until(lambda: said(h, LEAD))[0]


def test_stop_sign_out_and_a_crash_leave_a_chat_that_works(h):
    h.post("send", {"chat": LEAD, "text": "WAIT"})
    assert h.chats.about(LEAD)["busy"]
    h.post("interrupt", {"chat": LEAD})
    until(lambda: not h.chats.about(LEAD)["busy"])
    assert not said(h, LEAD, "note")
    h.post("send", {"chat": LEAD, "text": "SIGNEDOUT"})
    assert until(lambda: said(h, LEAD, "sign_in")) == ["claude"]
    until(lambda: not h.chats.about(LEAD)["busy"])
    h.post("send", {"chat": LEAD, "text": "CRASH"})
    assert "boom" in until(lambda: said(h, LEAD, "note"))[0]
    until(lambda: LEAD not in h.chats.live)
    h.post("send", {"chat": LEAD, "text": "still there?"})
    until(lambda: said(h, LEAD))


def test_a_codex_chat_answers_and_asks_before_a_command(h, w):
    chat = h.post("talk", {"card": "app:T-1", "provider": "codex"})["chat"]
    h.post("send", {"chat": chat, "text": "hi"})
    assert until(lambda: said(h, chat)) == ["Hello"] and h.chats.all[chat]["session"] == "th-1"
    until(lambda: not h.chats.about(chat)["busy"])
    h.post("send", {"chat": chat, "text": "RUN"})
    ask = until(lambda: h.chats.about(chat)["asks"])[0]
    assert ask["text"] == "gh pr merge 7"
    h.post("answer", {"chat": chat, "ask": ask["id"], "reply": {"allow": False}})
    assert until(lambda: said(h, chat)[1:]) == ["decline"]
    start = next(m for m in w.calls("codex") if m.get("method") == "thread/start")["params"]
    assert start["sandbox"] == "workspace-write" and start["approvalPolicy"] == "on-request" and "# home-chat" in start["developerInstructions"]


def test_the_end_of_a_run_tells_the_lead_agent_only_after_the_owner_used_it(h):
    h.run_ended("app", "", 0, "")
    time.sleep(0.2)
    assert not h.chats.entries(LEAD)
    h.post("send", {"chat": LEAD, "text": "hello"})
    until(lambda: said(h, LEAD) and not h.chats.about(LEAD)["busy"])
    h.run_ended("app", "", 1, "no network")
    assert until(lambda: said(h, LEAD, "event"))[0].startswith("[shipit] The run in app ended with an error (exit code 1).") and "no network" in until(lambda: said(h, LEAD)[1:])[0]


# ---------------------------------------------------------------- what the owner does


def test_merge_takes_only_the_code_that_the_owner_saw(h, w):
    with pytest.raises(ValueError, match="new code"):
        h.post("merge", {"card": "app:T-1", "sha": "old"})
    assert not [c for c in w.calls("gh") if "merge" in c]
    h.post("merge", {"card": "app:T-1", "sha": "abc123"})
    assert [c for c in w.calls("gh") if "merge" in c] == [["pr", "merge", "7", "--squash", "--repo", "me/app", "--match-head-commit", "abc123"]]


def test_a_change_goes_on_the_pr_and_starts_the_agents(h, w, monkeypatch, tmp_path):
    script = tmp_path / "ship.py"
    script.write_text("import sys, os, pathlib; pathlib.Path('ran').write_text(' '.join(sys.argv[1:]))")
    monkeypatch.setattr(actions, "ROLES", script)
    with pytest.raises(ValueError):
        h.post("change", {"card": "app:T-1", "text": " "})
    h.post("change", {"card": "app:T-1", "text": "Use blue"})
    assert ["pr", "review", "7", "--repo", "me/app", "--comment", "--body", "Use blue"] in w.calls("gh")
    until(lambda: (w.app / "ran").exists() and (w.app / "ran").read_text() == "shipit 7")
    until(lambda: not h.runs.active())


def test_only_one_run_goes_in_a_repo(h, monkeypatch):
    monkeypatch.setattr(actions, "running", lambda repo: {"pid": 1})
    with pytest.raises(ValueError, match="already runs"):
        h.post("run", {"repo": "app"})


def test_stop_makes_the_file_that_shipit_looks_for(h, monkeypatch, tmp_path):
    monkeypatch.setattr(actions, "running", lambda repo: {"pid": 1, "stop": str(tmp_path / "wave-stop")})
    h.post("stop_run", {"repo": "app"})
    assert (tmp_path / "wave-stop").exists()


# ---------------------------------------------------------------- who gets in


def call(h, method, path, data=None, **headers):
    c = http.client.HTTPConnection("127.0.0.1", h.server.server_port, timeout=5)
    c.request(method, path, json.dumps(data) if data is not None else None, {"Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in headers.items()}})
    r = c.getresponse()
    return r.status, r.read().decode(), r.getheader("Set-Cookie")


def test_the_window_gets_in_with_a_code_that_works_one_time(h):
    code = h.doors.code()
    assert call(h, "GET", "/")[0] == call(h, "GET", "/api/start")[0] == call(h, "GET", "/enter?code=x")[0] == 403
    status, _, cookie = call(h, "GET", f"/enter?code={code}")
    assert status == 303 and "HttpOnly" in cookie and "SameSite=Strict" in cookie and call(h, "GET", f"/enter?code={code}")[0] == 403
    cookie = cookie.split(";")[0]
    assert call(h, "GET", "/", Cookie=cookie)[0] == 200 and json.loads(call(h, "GET", "/api/start", Cookie=cookie)[1])["chats"][0]["id"] == LEAD
    assert call(h, "GET", "/../home.py", Cookie=cookie)[0] == call(h, "GET", "/%2e%2e/home.py", Cookie=cookie)[0] == 404
    assert call(h, "GET", "/api/start", Cookie=cookie, Host="evil.com")[0] == 403
    assert call(h, "POST", "/api/interrupt", {"chat": LEAD}, Cookie=cookie)[0] == 200
    assert call(h, "POST", "/api/interrupt", {"chat": LEAD}, Cookie=cookie, Origin="https://evil.com")[0] == 403


def test_the_page_of_the_container_gets_in_too(h):
    h.page = app.page.URL
    assert "Max-Age" in call(h, "GET", h.enter().removeprefix(h.page), Host="127.0.0.1:4747")[2]
    status, _, cookie = call(h, "GET", h.enter().removeprefix(h.page), Host="127.0.0.1:4747")
    assert status == 303
    ok = {"Cookie": cookie.split(";")[0], "Host": "127.0.0.1:4747"}
    assert call(h, "POST", "/api/interrupt", {"chat": LEAD}, Origin="http://127.0.0.1:4747", **ok)[0] == 200
    assert call(h, "POST", "/api/interrupt", {"chat": LEAD}, Origin="http://127.0.0.1:4748", **ok)[0] == 403


def test_a_browser_stays_logged_in_after_a_restart_and_the_file_does_not_let_anybody_in(h, w, tmp_path):
    cookie = h.doors.new_cookie()
    file = tmp_path / "home" / "browsers.json"
    again = app.Doors(file)
    assert again.knows(cookie) and cookie not in file.read_text() and file.stat().st_mode & 0o077 == 0
    assert not any(again.knows(x) for x in json.loads(file.read_text()))


@pytest.mark.parametrize("yes, status", [(True, 200), (False, 403)])
def test_a_new_browser_gets_in_only_when_the_owner_allows_it(h, yes, status):
    h.allow = lambda: yes
    code, _, cookie = call(h, "POST", "/api/knock", {}, Origin=h.url)
    assert code == status and bool(cookie) == yes
    assert not yes or call(h, "GET", "/api/start", Cookie=cookie.split(";")[0])[0] == 200


def test_no_site_and_no_simple_command_can_ask_the_owner(h):
    h.allow = lambda: pytest.fail("the owner was asked")
    assert call(h, "POST", "/api/knock", {}, Origin="https://evil.com")[0] == call(h, "POST", "/api/knock", {})[0] == 403


def test_the_app_does_not_start_again_while_something_works(h):
    assert h.quiet()
    h.post("send", {"chat": LEAD, "text": "WAIT"})
    assert not h.quiet()


def test_the_service_starts_at_the_login_and_finds_the_programs(tmp_path):
    x = app.service.plist("/r/roles.py", tmp_path / "log")
    assert x["RunAtLoad"] and x["KeepAlive"] and x["AbandonProcessGroup"] and x["ProgramArguments"][1:] == ["/r/roles.py", "home", "--service"] and x["EnvironmentVariables"]["PATH"]


def test_the_image_has_a_new_name_only_when_a_file_of_it_changed(tmp_path, monkeypatch):
    shutil.copytree(app.page.COMPOSE.parents[1], tmp_path / "home")
    monkeypatch.setattr(app.page, "COMPOSE", tmp_path / "home" / "container" / "compose.yaml")
    old = app.page.version()
    (tmp_path / "home" / "home.py").write_text("")
    assert app.page.version() == old
    (tmp_path / "home" / "web" / "app.js").write_text("new")
    assert app.page.version() != old


def test_the_container_and_the_app_use_the_same_ports():
    folder = app.page.COMPOSE.parent
    assert f"host.docker.internal:{app.page.PORT};" in (folder / "nginx.conf").read_text() and f"{app.page.URL.removeprefix('http://')}:8080" in app.page.COMPOSE.read_text()


def test_the_key_of_the_lead_agent_opens_no_merge(h, w):
    key = {"Authorization": f"Bearer {h.doors.agent}"}
    assert "app:T-1" in json.loads(call(h, "POST", "/agent", {"do": "state", "words": []}, **key)[1])["said"]
    assert call(h, "POST", "/agent", {"do": "state", "words": []}, Authorization="Bearer x")[0] == 403
    assert call(h, "POST", "/agent", {"do": "merge", "words": ["app:T-1"]}, **key)[0] == 400
    assert call(h, "POST", "/api/merge", {"card": "app:T-1", "sha": "abc123"}, **key)[0] == 403
    assert not [c for c in w.calls("gh") if "merge" in c]


# ---------------------------------------------------------------- the logins


def test_no_clear_answer_is_not_a_sign_out():
    assert accounts.read_claude('{"loggedIn": true, "subscriptionType": "max"}') == {"signed_in": True, "plan": "max"}
    assert accounts.read_claude('{"loggedIn": false}')["signed_in"] is False and accounts.read_claude("error")["signed_in"] is None
    assert accounts.read_codex("Logged in using ChatGPT\n") == {"signed_in": True, "plan": "ChatGPT"} and accounts.read_codex("Not logged in")["signed_in"] is False
    assert accounts.read_codex("")["signed_in"] is None


def test_result_of_the_world_is_a_real_one():
    assert {s["state"] for s in RESULT["items"]} <= set(home_world.sys.modules["wave_report"].NEXT)
