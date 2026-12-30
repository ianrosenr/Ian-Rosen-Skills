"""Free tests: the app corrects a failed check of a PR. The world of test_conflicts.py: real git, a false gh and a false agent.
Run: uv run --with pytest pytest tests/test_checks_fix_integration.py"""
import json
import os
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from test_conflicts import app, git, h, w  # noqa: F401  h and w are fixtures
import checks_pr  # noqa: E402
import drafts  # noqa: E402
import failed_checks  # noqa: E402
import item_steps  # noqa: E402
import plan_pr  # noqa: E402
import repos  # noqa: E402
from test_home import lists, needs_node  # noqa: E402

FIX = 'echo "LIMIT = 2" > a.py; say \'{"status":"done","files":[{"file":"a.py","how":"set the limit"}],"checks":["pytest: 1 passed"]}\''
NOTHING = "say '{\"status\":\"failing\",\"problem\":\"Change the text of the PR\"}'"


def check(conclusion, job=11, name="test", at=1):
    """A row of `statusCheckRollup`. conclusion "": it still runs."""
    return {"__typename": "CheckRun", "name": name, "workflowName": "CI", "conclusion": conclusion, "startedAt": f"2026-01-0{at}T00:00:00Z",
            "completedAt": f"2026-01-0{at}T00:01:00Z" if conclusion else None, "detailsUrl": f"https://github.com/me/app/actions/runs/1/job/{job}"}


@pytest.fixture(autouse=True)
def no_gates_of_other_tests():
    drafts._gates.clear()
    drafts._unknown.clear()


def red(w, rows=None, files=None, **more):
    """An open PR with no conflict, with these checks."""
    git(w.tmp / "other", "branch", "work-x", "main")
    w.commit(files or {"a.py": "LIMIT = 3\n"}, "work-x")
    w.pr = {"number": 7, "title": "A limit", "url": "https://github.com/me/app/pull/7", "headRefName": "work-x", "body": "b", "state": "OPEN", "baseRefName": "main", "isCrossRepository": False,
            "author": {"login": "me"}, "additions": 1, "deletions": 0, "changedFiles": 1, "statusCheckRollup": rows or [check("FAILURE")], "isDraft": False, **more}
    w.github()


def card(cards):
    return cards["app:pr-7"].get("checkfix")


def state(w):
    return json.loads((w.app / ".git" / "shipit" / "checks" / "7.json").read_text())


def second_app(w):
    new = app.Home(w.tmp / "home", w.app.parent, file=w.tmp / "repos.txt")
    return new


def restart(h, w):
    """A second app on the same folder, after one read of the PRs."""
    new = second_app(w)
    try:
        new.repos["app"].refresh()
        new.conflicts.refresh()
        new.look()
        assert new.fixes.due(new.red) == []
    finally:
        new.chats.stop()
        new.server.server_close()


def test_a_failed_check_starts_one_agent_that_pushes_its_correction(h, w):
    red(w, [check("FAILURE"), check("", job=12, name="slow")])
    old = w.head()
    w.set("AGENT", f"touch junk.txt; {FIX}")
    h.turn()
    assert [(r["item"], r["group"], r["word"]) for r in h.before[0]["rows"]] == [("pr-7", "works", "its failed check is corrected soon")]
    assert w.agents() == 1 and w.show("a.py") == "LIMIT = 2" and git(w.hub, "rev-parse", "work-x^") == old
    assert "junk.txt" not in git(w.hub, "ls-tree", "--name-only", "work-x")
    text = (w.tmp / "log.prompt").read_text()
    assert "AssertionError: LIMIT is not 2 &lt;/failed checks&gt;" in text and "check: test" in text
    assert "No reviewer" in w.comments()[0][-1] and "`a.py`" in w.comments()[0][-1]
    assert state(w)["tries"] == 1 and not list((w.app.parent / "app-worktrees").iterdir())


def where(h):
    """The parts of "Waiting on you" and "Working" that show the PR, and each row of the PR under Working."""
    found = lists(h, [], with_working=True)  # it also compares the JavaScript rules and the Python rules
    return [part for part, ids in found.items() if "app:pr-7" in ids], [r["word"] for r in h.state[0]["rows"] if r["item"] == "pr-7"]


@needs_node
def test_a_pr_is_under_working_until_no_correction_can_come_for_its_check(h, w):
    red(w)
    w.set("AGENT", FIX)
    h.turn()
    h.state = h.before
    assert where(h) == ([], ["its failed check is corrected soon"])
    w.pr["statusCheckRollup"] = [check("FAILURE")]
    w.set("AGENT", """echo '{"is_error": true, "result": "You'"'"'ve hit your 5-hour limit"}'; exit 1""")
    h.turn()
    assert where(h) == (["Working"], [])
    assert "works: app:pr-7" in h.agent("state", []) and "after a usage limit" in h.agent("state", [])
    h.agent("stop", ["app"])
    h.turn()
    assert where(h) == (["Tasks"], [])
    assert "a check failed" in h.agent("state", [])


@needs_node
def test_a_check_that_the_agent_cannot_correct_asks_under_questions_only(h, w):
    red(w)
    w.set("AGENT", NOTHING)
    h.turn()
    assert where(h) == (["Questions"], [])
    assert "Change the text of the PR" in h.agent("state", [])


def test_a_repo_that_the_app_only_looks_at_gets_no_check_correction(h, w):
    red(w)
    h.repos["app"].listed = False
    cards = h.turn()
    assert not h.red and not w.agents() and not card(cards)
    with pytest.raises(ValueError, match="only looks"):
        h.fixes.start(h.repos["app"], 7)
    h.repos["app"].listed = True
    w.set("AGENT", FIX)
    h.turn()
    assert w.agents() == 1


def test_two_tries_with_no_pass_wait_for_the_owner_and_a_pass_starts_the_count_again(h, w):
    red(w)
    w.set("AGENT", 'echo "# try" >> a.py; say \'{"status":"done"}\'')
    h.turn()
    h.turn()  # the new commit fails too
    assert w.agents() == 2
    found = card(h.turn())
    assert w.agents() == 2 and found["kind"] == "failed" and "2 corrections in a row" in found["text"] and "test" in found["text"]
    assert found["text"] in h.agent("state", [])
    h.post("fix", {"card": "app:pr-7"})
    h.turn()
    assert w.agents() == 3 and card(h.turn())["kind"] == "failed"
    w.pr["statusCheckRollup"] = [check("SUCCESS")]
    cards = h.turn()
    assert card(cards) is None and cards["app:pr-7"]["fixed"]["code"] == ["a.py"] and state(w)["tries"] == 0
    w.pr["statusCheckRollup"] = [check("FAILURE")]
    h.turn()
    assert w.agents() == 4


def test_a_try_that_changes_no_file_gives_the_reason_and_never_repeats(h, w):
    red(w)
    old = w.head()
    w.set("AGENT", NOTHING)
    assert card(h.turn()) == {"kind": "failed", "text": "Change the text of the PR"}
    h.turn()
    assert w.agents() == 1 and w.head() == old
    restart(h, w)


@pytest.mark.parametrize("files, agent, why", [
    ({"a.py": "1\n", "test_a.py": "assert 1\n"}, "rm test_a.py; say '{\"status\":\"done\"}'", "deletes the test file test_a.py"),
    (None, "mkdir -p .github/workflows; echo x > .github/workflows/ci.yml; git add .github; say '{\"status\":\"done\"}'", "changes .github/workflows/ci.yml"),
    (None, f"{FIX}; git commit -qam x", "made a commit itself"),
    ({"a.py": "1\n", "test_a.py": "assert 1\n"}, ": > test_a.py; say '{\"status\":\"done\"}'", "empties or skips tests in test_a.py"),
    ({"a.py": "1\n", "test_a.py": "assert 1\n"}, "echo 'pytest.skip()' >> test_a.py; say '{\"status\":\"done\"}'", "empties or skips tests in test_a.py"),
    ({"a.py": "1\n", "conftest.py": "x = 1\n"}, "echo 'y = 2' >> conftest.py; say '{\"status\":\"done\"}'", "the settings of the tests"),
    (None, "echo x > AGENTS.md; git add AGENTS.md; say '{\"status\":\"done\"}'", "the rules of the agents"),
    *[(None, f"mkdir -p $(dirname {f}); echo x > {f}; git add -f {f}; say '{{\"status\":\"done\"}}'", "the rules of the agents") for f in (".claude/settings.json", ".mcp.json", "hooks/a.py")],
    *[(None, f"echo x > {f}; git add {f}; say '{{\"status\":\"done\"}}'", "the settings of the tests") for f in ("pyproject.toml", "package.json", "jest.config.js")],
    (None, "mkdir -p .github/actions; echo x > .github/actions/a.yml; git add .github; say '{\"status\":\"done\"}'", "a file of CI or of a deploy"),
])
def test_a_correction_that_shipit_refuses_is_not_pushed(h, w, files, agent, why):
    red(w, files=files)
    old = w.head()
    w.set("AGENT", agent)
    assert why in card(h.turn())["text"] and w.head() == old and not w.comments()


@pytest.mark.parametrize("how", ["changes", "chat", "build", "run"])
def test_a_branch_that_somebody_uses_waits_and_an_idle_chat_does_not_block(h, w, monkeypatch, how):
    red(w)
    folder = w.app.parent / "app-worktrees" / "work-x"
    git(w.app, "fetch", "-q")
    git(w.app, "worktree", "add", "-q", "-b", "work-x", str(folder), "origin/work-x")
    w.set("AGENT", FIX)
    h.chats.add("app:work-x", "c", folder, repo="app")
    if how == "changes":
        (folder / "new.py").write_text("x")
    elif how == "chat":
        monkeypatch.setitem(h.chats.live, "app:work-x", {"busy": True, "asks": {}})
    elif how == "build":
        h.chats.update("app:work-x", build={"place": str(w.tmp), "pid": 0})
    else:
        monkeypatch.setattr(h.runs, "active", lambda: [{"repo": "app", "pr": "7"}])
    cards = h.turn()
    assert w.agents() == 0 and (card(cards) or {}).get("kind") == ("off" if how == "changes" else None)
    (folder / "new.py").unlink(missing_ok=True)
    h.chats.live.pop("app:work-x", None)
    h.chats.update("app:work-x", build=None)
    monkeypatch.setattr(h.runs, "active", lambda: [])
    h.turn()
    assert w.agents() == 1 and git(folder, "rev-parse", "HEAD") == w.head()  # the folder of the idle chat follows


@pytest.mark.parametrize("more", [{"isCrossRepository": True}, {"author": {"login": "other"}}, {"baseRefName": "dev"}])
def test_a_pr_that_is_not_the_owners_to_main_gets_nothing(h, w, more):
    red(w, **more)
    w.set("AGENT", FIX)
    h.turn()
    assert w.agents() == 0


def test_stop_turns_it_off_and_a_usage_limit_is_no_try(h, w):
    red(w)
    h.agent("stop", ["app"])
    assert "Stop" in card(h.turn())["text"] and w.agents() == 0
    h.agent("start", ["app"])
    w.set("AGENT", """echo '{"is_error": true, "result": "You'"'"'ve hit your 5-hour limit"}'; exit 1""")
    assert card(h.turn())["kind"] == "later" and w.agents() == 1 and not state(w).get("tries")


def test_an_agent_that_says_usage_limit_uses_a_try(h, w):
    red(w)
    w.set("AGENT", """say '{"status":"failing","problem":"X reached its usage limit. The limit starts again at 2020-01-01 00:00."}'""")
    assert card(h.turn())["kind"] == "failed" and state(w)["tries"] == 1
    h.turn()
    assert w.agents() == 1


def test_a_log_comes_only_from_the_repo_of_the_pr(monkeypatch):
    asked = []
    monkeypatch.setattr(checks_pr, "run", lambda *a, **k: asked.append(a) or "secret words")
    link = "https://github.com/me/app/actions/runs/1/job/11"
    rows = [{"context": "a", "targetUrl": link.replace("me/", "other/")}, {"context": "b", "targetUrl": "https://evil.example/?u=" + link}]
    assert "secret words" not in checks_pr.logs(".", rows, "me/app") and not asked
    assert "secret words" in checks_pr.logs(".", [{"context": "c", "targetUrl": link}], "me/app")


def test_one_correction_in_a_repo_for_both_kinds(h, w):
    red(w)
    h.fixes.now[("app", 8)] = "conflicts"
    h.repos["app"].refresh()
    h.conflicts.refresh()
    h.look()
    assert h.fixes.due(h.red) == []
    with pytest.raises(ValueError, match="already corrects"):
        h.fixes.start(h.repos["app"], 7)
    h.fixes.now.clear()


def test_a_draft_with_only_the_gate_becomes_ready_and_passes_only_with_the_new_run(h, w):
    gate = check("FAILURE", job=22, name="skill-tests")
    red(w, [gate, check("SUCCESS", name="tests")], isDraft=True)
    drafts.register(w.app / ".git", 7, "work-x", w.head())
    cards = h.turn()
    assert w.agents() == 0 and card(cards) is None
    assert ["pr", "ready", "7"] in [json.loads(x) for x in (w.tmp / "log").read_text().splitlines()]
    w.pr["isDraft"] = False
    w.github()
    assert repos.checks(w.pr) == "failed"  # the old run of the gate
    w.pr["statusCheckRollup"].append(check("SUCCESS", job=23, name="skill-tests", at=2))
    assert repos.checks(w.pr) == "passed"


def later(monkeypatch, module):
    """The clock of this module is one hour later."""
    wall, steady = time.time, time.monotonic
    monkeypatch.setattr(module, "time", SimpleNamespace(time=lambda: wall() + 3600, monotonic=lambda: steady() + 3600, strptime=time.strptime))


@needs_node
def test_a_correction_that_somebody_removed_from_the_branch_leaves_the_pr_under_tasks(h, w, monkeypatch):
    red(w)
    old = w.head()
    w.set("AGENT", FIX)
    h.turn()
    git(w.hub, "update-ref", "refs/heads/work-x", old)  # a force push back
    h.turn()
    assert where(h) == ([], ["an agent corrects its failed check"])  # GitHub can still show the old commit
    later(monkeypatch, failed_checks)
    h.turn()
    assert where(h) == (["Tasks"], []) and w.agents() == 1


@needs_node
def test_a_draft_gate_with_no_answer_after_two_tries_asks_nothing(h, w):
    red(w)
    w.set("AGENT", 'echo "# try" >> a.py; say \'{"status":"done"}\'')
    h.turn()
    h.turn()
    w.pr.update(isDraft=True, statusCheckRollup=[check("FAILURE", job=22, name="skill-tests"), check("SUCCESS", name="tests")])
    w.set("JOBS_DOWN", "1")
    h.turn()
    assert where(h) == (["Working"], []) and w.agents() == 2


@needs_node
def test_a_pr_that_became_ready_waits_for_the_new_run_of_its_gate(h, w, monkeypatch):
    red(w, [check("FAILURE", job=22, name="skill-tests"), check("SUCCESS", name="tests")], isDraft=True)
    drafts.register(w.app / ".git", 7, "work-x", w.head())
    h.turn()
    w.pr["isDraft"] = False
    h.turn()
    assert where(h) == (["Working"], []) and "checks run" in h.agent("state", [])
    later(monkeypatch, repos)  # GitHub never ran the check again
    h.turn()
    assert where(h) == (["Tasks"], []) and "a check failed" in h.agent("state", [])


def test_a_work_chat_hears_the_end_of_the_checks_one_time_for_each_commit(h, w):
    red(w, [check("")])
    folder = w.app.parent / "app-worktrees" / "work-x"
    git(w.app, "fetch", "-q")
    git(w.app, "worktree", "add", "-q", "-b", "work-x", str(folder), "origin/work-x")
    h.chats.add("app:work-x", "c", folder, "home-work", repo="app")
    h.builds.tell("app:work-x", {"state": "pr", "url": w.pr["url"]}, hold=True)
    said = lambda home: [e["text"] for e in home.chats.entries("app:work-x") if "checks of PR" in e["text"]]  # noqa: E731

    def read(home):
        w.github()
        home.repos["app"].refresh()
        app.check_news.tell(home.chats, home.repos)

    read(h)
    assert said(h) == []
    w.pr["statusCheckRollup"] = [check("SUCCESS")]
    read(h)
    read(h)
    assert said(h) == ["[shipit] The checks of PR #7 passed."]
    w.commit({"b.py": "1\n"}, "work-x")
    w.pr["statusCheckRollup"] = [check("FAILURE")]
    new = second_app(w)  # after a restart
    try:
        read(new)
        read(new)
        assert said(new)[1:] == ["[shipit] The checks of PR #7 failed."]
    finally:
        new.chats.stop()
        new.server.server_close()


@pytest.mark.parametrize("old_gh", ["", "1"])
def test_the_agent_gets_the_log_while_the_run_works_and_an_old_folder_does_not_stop_it(h, w, old_gh):
    red(w)
    w.set("OLD_GH", old_gh)
    git(w.app, "fetch", "-q")
    git(w.app, "worktree", "add", "-q", "--detach", str(w.app.parent / "app-worktrees" / "checks-7"), "origin/work-x")  # of a correction that was killed
    w.set("RUN_WORKS", "1")
    w.set("AGENT", FIX)
    h.turn()
    assert w.agents() == 1 and w.show("a.py") == "LIMIT = 2"
    assert "the log of the one job" in (w.tmp / "log.prompt").read_text()


def test_an_error_before_the_agent_is_no_try(h, w):
    red(w)
    w.set("GH_DOWN", "1")
    w.set("AGENT", FIX)
    h.turn()
    h.turn()
    assert w.agents() == 0 and not state(w).get("tries")
    w.set("GH_DOWN", "")
    h.turn()
    assert w.agents() == 1


def test_shipit_does_not_merge_a_plan_pr_that_an_agent_corrected(h, w):
    red(w, files={"README.md": "text\n"})
    w.set("AGENT", 'echo more >> README.md; say \'{"status":"done"}\'')
    h.turn()
    ok, why = plan_pr.merge({"number": 7, "headRefOid": w.head(), "files": [{"path": "README.md"}]}, w.app, timeout=0)
    assert not ok and "no reviewer" in why


@pytest.mark.parametrize("line", ["self.skipTest('no')", "raise unittest.SkipTest", "@skipIf(True, 'no')", "@pytest.mark.skip"])
def test_each_way_to_skip_a_test_is_found(line):
    assert checks_pr.SKIP.search(line)


@pytest.mark.parametrize("name, test", [
    ("spec/user_spec.rb", True), ("src/user_spec.rb", True), ("src/FooTest.java", True), ("Tests/AppTests.swift", True), ("e2e/login.cy.ts", True),
    ("conftest.py", True), ("test_a.py", True), ("web/a.test.tsx", True), ("src/latest.java", False), ("src/contest.py", False), ("a.py", False),
])
def test_which_files_are_test_files(name, test):
    assert bool(checks_pr.TEST_FILE.search(name)) == test


def test_github_with_no_steps_is_not_asked_again_at_once(monkeypatch):
    asked = []
    monkeypatch.setattr(drafts, "run", lambda *a, **k: asked.append(a) or '{"message": "rate limit"}')
    assert [drafts.is_gate(".", check("FAILURE")) for _ in range(3)] == [None] * 3 and len(asked) == 1


def test_the_page_says_that_an_agent_corrects_the_check(tmp_path):
    (tmp_path / "state.json").write_text(json.dumps({"agents": {"check-fix": {"at": 1}}}))
    assert "An agent corrects the failed check." in [text for _, text in item_steps.of_run(tmp_path)]


@pytest.mark.parametrize("module", ["builds", "check_news"])
def test_a_module_of_the_app_can_be_the_first_import(module):
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    subprocess.run([sys.executable, "-c", f"import {module}"], env=env, check=True)
