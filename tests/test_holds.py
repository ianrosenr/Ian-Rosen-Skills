"""Free tests of the holds: skills/shipit/holds.py, home/held.py and the merges that they stop. Run: uv run --with pytest pytest tests/test_holds.py"""
import json
import os
import subprocess
import sys

import pytest

from home_world import PR, URL
from test_builds import WORK, act, chat  # noqa: F401
from test_home import git, works_on  # noqa: F401
from test_home import app, cards, h, lists, make, needs_node, other_pr, repos, show, skills, until, w, wave  # noqa: F401

import builds  # noqa: E402
import held  # noqa: E402
import holds  # noqa: E402
from chats import LEAD  # noqa: E402

OTHER = "https://github.com/me/app/pull/9"


def lead(h, *words):
    return subprocess.run([sys.executable, app.HERE / "act.py", *words], env={**os.environ, **h.chats.env, **h.chats.lead_env}, capture_output=True, text=True)


def github(w, states=None, every=()):
    w.prs.with_name(w.prs.name + ".seen").write_text(json.dumps({"states": states or {}, "all": list(every)}))


def kept(h):
    return holds.load(h.repos["app"].common)


def refresh(h):
    h.refresh()
    h.look()


@needs_node
def test_a_held_pr_is_not_ready_and_shows_under_working_with_its_reason(h):
    r = lead(h, "hold", URL, "It has the old video length")
    assert r.returncode == 0, r.stderr
    assert cards(h)["app:T-1"]["held"] == {"reason": "It has the old video length", "after": ""}
    assert lists(h, with_working=True) == {"Questions": ["app:T-2"], "Tasks": ["app:T-3"], "Working": ["app:T-1"]}
    state = h.agent("state", [])
    assert f"  on hold, does not wait for the owner: app:T-1 Login page [PR] {URL} On hold: It has the old video length" in state
    assert f"  hold: {URL} On hold: It has the old video length" in state
    assert "waits for the owner: app:T-1" not in state


@needs_node
def test_the_owner_ends_a_hold_on_the_card_and_the_lead_agent_with_release(h):
    for end in (lambda: h.post("release", {"card": "app:T-1"}), lambda: lead(h, "release", "app:T-1")):
        lead(h, "hold", "app:T-1", "old")
        end()
        assert not kept(h) and "held" not in cards(h)["app:T-1"] and lists(h)["PRs"] == ["app:T-1"]
    assert "No hold on app:T-1" in lead(h, "release", "app:T-1").stderr


@needs_node
def test_a_held_pr_whose_chat_asks_stays_under_questions(h):
    chat = h.post("talk", {"card": "app:T-1"})["chat"]
    lead(h, "hold", "app:T-1", "old")
    h.post("send", {"chat": chat, "text": "PROPOSE"})
    until(lambda: h.chats.about(chat)["question"])
    assert lists(h)["Questions"] == ["app:T-1", "app:T-2"] and cards(h)["app:T-1"]["held"]["reason"] == "old"


def test_the_app_does_not_merge_a_held_pr(h, w):
    holds.save(h.repos["app"].common, [{"pr": 7, "reason": "old", "after": "", "id": 1}])  # the window did not look yet
    with pytest.raises(ValueError, match="on hold: old. End the hold first"):
        h.post("merge", {"card": "app:T-1", "sha": "abc123"})
    assert not [c for c in w.calls("gh") if c[:2] == ["pr", "merge"]]


def test_a_hold_posts_and_merges_nothing(h, w):
    lead(h, "hold", URL, "old")
    refresh(h)
    lead(h, "release", URL)
    assert {tuple(c[:2]) for c in w.calls("gh")} <= {("pr", "list"), ("pr", "view"), ("api", "user")}


def test_a_second_hold_replaces_the_reason_and_the_pr_to_merge_first(h):
    lead(h, "hold", "app:T-1", "one", OTHER)
    lead(h, "hold", URL, "two")
    assert [(x["reason"], x["after"], x["pr"]) for x in kept(h)] == [("two", "", 7)]


@pytest.mark.parametrize("words, problem", [
    (("app:T-1", "  "), "needs a reason"), (("app:T-99", "x"), "No item and no work chat"), (("nope:T-1", "x"), "Name a PR"),
    (("https://github.com/me/else/pull/1", "x"), "not in your folder"), (("app:T-1", "x", "soon"), "full address"), (("app:T-1", "x", URL), "its own merge")])
def test_a_wrong_hold_is_refused(h, words, problem):
    r = lead(h, "hold", *words)
    assert r.returncode == 1 and problem in r.stderr and not kept(h)


@pytest.mark.parametrize("who", ["work chat", "item chat", "shared key"])
@pytest.mark.parametrize("do", ["hold", "release"])
def test_only_the_lead_agent_can_hold_and_release(h, do, who):
    caller = {"work chat": "app:work-x-1", "item chat": "app:T-1", "shared key": ""}[who]
    key = h.doors.key(caller) if caller else h.doors.agent
    words = [do, "app:T-1", *(["x"] if do == "hold" else [])]
    r = subprocess.run([sys.executable, app.HERE / "act.py", *words], env={**os.environ, **h.chats.env, "IRS_HOME_TOKEN": key}, capture_output=True, text=True)
    assert r.returncode == 1 and "Only the lead agent" in r.stderr and not kept(h)


@needs_node
def test_a_hold_on_a_building_item_shows_on_it_and_stays_on_its_pr(h, w, wave, monkeypatch):  # noqa: F811
    wave("T-4: runs: impl-1")
    h.look()
    assert lead(h, "hold", "app:T-4", "old").returncode == 0
    assert h.state[0]["rows"][0]["held"]["reason"] == "old"
    show(h, w, PR, other_pr(9, "t-4-search", title="T-4: Search"))
    monkeypatch.undo()  # the run ended
    monkeypatch.setattr(repos, "lock_path", lambda repo: w.lock)
    refresh(h)
    card = next(c for c in cards(h).values() if c["item"] == "T-4")
    assert card["held"]["reason"] == "old" and card["id"] not in lists(h).get("PRs", [])
    assert [x["pr"] for x in kept(h)] == [9]


@needs_node
def test_a_hold_on_the_build_of_a_work_chat_stays_on_its_pr(h, w, chat):  # noqa: F811
    x = chat()
    assert lead(h, "hold", x, "old").returncode == 0
    assert next(r for r in h.state if r["name"] == "Skills")["held"] == {x: {"reason": "old", "after": ""}}
    w.set_prs([other_pr(9, x.split(":")[1], url="https://github.com/me/Skills/pull/9")])
    h.repos["Skills"].github = "me/Skills"
    refresh(h)
    assert [c["held"]["reason"] for c in cards(h).values() if c["repo"] == "Skills" and c["pr"]] == ["old"]


def test_a_hold_ends_after_the_pr_to_merge_first_is_merged(h, w):
    lead(h, "hold", URL, "old", OTHER)
    for state in ("OPEN", "CLOSED"):
        github(w, {OTHER: state})
        refresh(h)
        assert kept(h)
    github(w, {OTHER: "MERGED"})
    refresh(h)
    assert not kept(h)


@pytest.mark.parametrize("state", ["MERGED", "CLOSED"])
def test_a_hold_goes_away_with_its_own_pr_and_stays_with_no_answer(h, w, state):
    lead(h, "hold", URL, "old")
    w.set_prs([])
    refresh(h)  # GitHub does not list it, and says nothing more
    assert kept(h)
    w.prs.write_text("no json")
    refresh(h)
    assert kept(h)
    w.set_prs([])
    github(w, {URL: state})
    refresh(h)
    assert [x.get("closed") for x in kept(h)] == ([True] if state == "CLOSED" else [])  # a closed PR can open again
    assert "hold:" not in h.short_state() and "No hold on" in lead(h, "release", "app:T-1").stderr


def test_a_pr_that_was_closed_and_opens_again_is_still_held(h, w):
    lead(h, "hold", URL, "old")
    w.set_prs([])
    github(w, {URL: "CLOSED"})
    refresh(h)
    assert holds.find(h.repos["app"].common, number=7) and not holds.find(h.repos["app"].common, number=8, item="T-1", branch="t-1-login")
    w.set_prs([PR])
    refresh(h)
    assert cards(h)["app:T-1"]["held"]["reason"] == "old" and "closed" not in kept(h)[0]


def test_an_item_hold_goes_away_when_its_pr_ended_before_the_app_saw_it(h, w):
    lead(h, "hold", "app:T-4", "old")
    old = {"number": 9, "state": "CLOSED", "headRefName": "t-4-search", "createdAt": "2000-01-01T00:00:00Z", "isCrossRepository": False}
    github(w, every=[old])
    refresh(h)
    assert kept(h)  # a PR from before the hold
    github(w, every=[old, {**old, "state": "MERGED", "createdAt": "2999-01-01T00:00:00Z"}])
    refresh(h)
    assert not kept(h)


def test_release_ends_a_hold_on_an_item_that_left_the_plan(h, w):
    lead(h, "hold", "app:T-4", "old")
    plan = w.app / "plan.md"
    plan.write_text(plan.read_text().replace("T-4: Search", "T-5: Search"))
    assert lead(h, "release", "app:T-4").returncode == 0 and not kept(h)


def test_a_hold_stays_after_a_restart_of_the_app(h, w, tmp_path):
    lead(h, "hold", URL, "old")
    second = app.Home(make(tmp_path / "home2"), w.root)
    try:
        for r in second.repos.values():
            r.refresh()
        second.look()
        assert cards(second)["app:T-1"]["held"]["reason"] == "old"
    finally:
        second.chats.stop()
        second.server.server_close()


# ------------------------------------------------------------ an item that builds in another repo

LIB = "https://github.com/me/lib/pull/7"


@pytest.fixture
def lib(h, w):
    """A second repo, me/lib, that builds T-4 of the plan of app. The PR of app:T-1 is there too, with the number of an app PR."""
    folder = w.root / "lib"
    folder.mkdir()
    git(folder, "init", "-q", "-b", "main")
    git(folder, "remote", "add", "origin", "https://github.com/me/lib.git")
    plan = w.app / "plan.md"
    plan.write_text(plan.read_text().replace("T-4: Search", "T-4: Search (repo: lib)"))
    h.repos["lib"] = repos.Repo(folder)
    h.repos["lib"].prs = [{**PR, "url": LIB}]
    result = w.app / ".git" / "shipit" / "wave-result.json"
    result.write_text(result.read_text().replace(URL, LIB))
    h.repos["app"].prs = [other_pr(7, "work-other")]  # the same number, and nothing to do with T-1
    h.look()
    return h.repos["lib"]


@pytest.mark.parametrize("word", [LIB, "app:T-1"])
def test_a_hold_on_a_pr_in_another_repo_holds_that_card_only(h, w, lib, word):
    assert lead(h, "hold", word, "old").returncode == 0
    assert cards(h)["app:T-1"]["held"]["reason"] == "old" and "held" not in cards(h)["app:pr-7"]
    assert not kept(h) and holds.load(lib.common)[0]["pr"] == 7
    with pytest.raises(ValueError, match="on hold: old"):
        h.post("merge", {"card": "app:T-1", "sha": "abc123"})
    assert not [c for c in w.calls("gh") if c[:2] == ["pr", "merge"]]
    assert lead(h, "release", word).returncode == 0 and not holds.load(lib.common)


def built(**more):
    return {**PR, "number": 31, "url": "https://github.com/me/lib/pull/31", "title": "T-4: Search", "headRefName": "t-4-search", "body": "plan.md is in me/app.", **more}


def test_a_hold_on_a_building_item_moves_to_its_pr_in_the_other_repo(h, lib, monkeypatch):
    assert lead(h, "hold", "app:T-4", "old").returncode == 0
    assert [(x["item"], x["in"]) for x in kept(h)] == [("T-4", "lib")]
    lib.prs = [built()]
    held.tidy(h.repos["app"], h.repos)
    assert not kept(h) and [(x["pr"], x["branch"], x["item"]) for x in holds.load(lib.common)] == [(31, "t-4-search", "")]
    lib.prs = []
    monkeypatch.setattr(held, "gh", lambda *a: {"state": "MERGED"})
    held.tidy(lib, h.repos)
    assert not holds.load(lib.common)


@pytest.mark.parametrize("state, left", [("MERGED", []), ("CLOSED", [True])])
def test_a_hold_on_an_item_ends_when_its_pr_in_the_other_repo_ended_first(h, lib, monkeypatch, state, left):
    lead(h, "hold", "app:T-4", "old")
    monkeypatch.setattr(held, "gh", lambda *a: [built(state=state, createdAt="2999-01-01T00:00:00Z")])
    held.tidy(h.repos["app"], h.repos)
    assert not kept(h) and [x.get("closed") for x in holds.load(lib.common)] == left


@needs_node
def test_a_held_pr_with_a_question_about_its_conflict_stays_under_questions(h):
    lead(h, "hold", URL, "old")
    cards(h)["app:T-1"]["conflict"] = {"kind": "question", "text": "Keep red or blue?"}
    assert lists(h)["Questions"] == ["app:T-1", "app:T-2"]
    state = h.short_state()
    assert f"  waits for the owner: app:T-1 Login page [PR] {URL} checks passed Keep red or blue? On hold: old" in state


# ------------------------------------------------------------ an item that builds in a repo that the app does not list


@pytest.fixture
def unlisted(h, lib):
    """me/lib has no plan.md, so the app does not list it."""
    del h.repos["lib"]
    h.look()
    return repos.Repo(lib.folder)


@pytest.mark.parametrize("word", [LIB, "app:T-1"])
def test_a_hold_holds_a_card_of_a_repo_that_is_not_listed(h, w, unlisted, word):
    r = lead(h, "hold", word, "old")
    assert r.returncode == 0, r.stderr
    assert cards(h)["app:T-1"]["held"]["reason"] == "old"
    assert f"  hold: {word} On hold: old" in h.short_state()
    with pytest.raises(ValueError, match="on hold: old. End the hold first"):
        h.post("merge", {"card": "app:T-1", "sha": "abc123"})
    assert not [c for c in w.calls("gh") if c[:2] == ["pr", "merge"]]
    assert lead(h, "release", word).returncode == 0 and not holds.load(unlisted.common) and not kept(h)


@pytest.mark.parametrize("end, left", [("MERGED", []), ("CLOSED", [True])])
def test_an_item_hold_moves_to_its_pr_in_a_repo_that_is_not_listed_and_ends_with_it(h, unlisted, monkeypatch, end, left):
    assert lead(h, "hold", "app:T-4", "old").returncode == 0
    monkeypatch.setattr(held, "gh", lambda *a: None)
    h.refresh()
    assert [(x["item"], x["in"]) for x in kept(h)] == [("T-4", "lib")]
    monkeypatch.setattr(held, "gh", lambda *a: [built(state="OPEN", createdAt="2000-01-01T00:00:00Z")])
    h.refresh()
    assert not kept(h) and [x["pr"] for x in holds.load(unlisted.common)] == [31]
    monkeypatch.setattr(held, "gh", lambda *a: None)
    h.refresh()
    assert [x.get("closed") for x in holds.load(unlisted.common)] == [None]
    monkeypatch.setattr(held, "gh", lambda *a: {"state": end})
    h.refresh()
    assert [x.get("closed") for x in holds.load(unlisted.common)] == left


def test_release_of_an_item_ends_its_hold_that_moved_to_a_repo_that_is_not_listed(h, unlisted, monkeypatch):
    lead(h, "hold", "app:T-4", "old")
    monkeypatch.setattr(held, "gh", lambda *a: [built(state="OPEN", createdAt="2999-01-01T00:00:00Z")])
    h.refresh()
    r = lead(h, "release", "app:T-4")
    assert r.returncode == 0, r.stderr
    assert not holds.load(unlisted.common)


# ------------------------------------------------------------ a hold that moves to a PR with a hold


@pytest.mark.parametrize("other", [False, True])
@pytest.mark.parametrize("newer", ["item", "pr"])
def test_a_hold_that_moves_to_its_pr_keeps_the_newer_hold_on_it(h, lib, other, newer):
    repo, item = (lib, "T-4") if other else (h.repos["app"], "T-2")
    repo.prs = []  # the app does not see the PR yet, so the two holds are not on one target
    url = f"https://github.com/{repo.github}/pull/31"
    sets = {"item": (f"app:{item}", "from the item", OTHER), "pr": (url, "from the PR", "")}
    for name in sorted(sets, key=lambda name: name == newer):
        r = lead(h, "hold", *[x for x in sets[name] if x])
        assert r.returncode == 0, r.stderr
    repo.prs = [built(url=url, title=f"{item}: Search", headRefName=f"{item.lower()}-search")]
    held.tidy(h.repos["app"], h.repos)
    assert [(x["reason"], x["after"], x["pr"]) for x in holds.load(repo.common)] == [(sets[newer][1], sets[newer][2], 31)]
    assert not other or not kept(h)


@needs_node
def test_a_held_pr_with_a_question_and_a_chat_that_works_shows_under_questions_and_working(h):
    lead(h, "hold", URL, "old")
    chat = h.post("talk", {"card": "app:T-1"})["chat"]
    works_on(h, chat)
    cards(h)["app:T-1"]["conflict"] = {"kind": "question", "text": "Keep red or blue?"}
    assert lists(h, with_working=True) == {"Questions": ["app:T-1", "app:T-2"], "Tasks": ["app:T-3"], "Working": ["app:T-1"]}
    line = next(x for x in h.short_state().splitlines() if x.startswith("  waits for the owner: app:T-1 "))
    assert f"the chat {chat} works on it On hold: old" in line


@needs_node
def test_a_held_pr_has_no_place_in_the_drafts_or_the_merge_order(h, w):
    blocked, draft = other_pr(9, "work-b", body="Merge after: #7"), other_pr(10, "work-c", isDraft=True)
    assert show(h, w, PR, blocked, draft)["app:pr-9"]["order"] == "Merge #7 first"
    assert lists(h, with_working=True)["Drafts"] == ["app:pr-10"]
    for pr in (blocked, draft):
        lead(h, "hold", pr["url"], "old")
    found = lists(h, with_working=True)
    assert found["PRs"] == ["app:T-1"] and "Drafts" not in found and found["Working"] == ["app:pr-9", "app:pr-10"]
    assert not {"order", "first"} & set(cards(h)["app:pr-9"])
    state = h.short_state()
    assert "Merge #7 first" not in state
    for number in (9, 10):
        assert any(x.startswith(f"  on hold, does not wait for the owner: app:pr-{number} ") for x in state.splitlines()), state
