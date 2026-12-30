"""A draft PR of shipit that cannot become ready says why, in the app: a false gh, real git and the rules of the window.
Run: uv run --with-requirements tests/requirements.txt pytest tests/integration/test_stuck_drafts.py"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_home import bare, cards, h, in_bare, lists, needs_node, other_pr, show, w  # noqa: E402,F401  (fixtures)

import drafts  # noqa: E402
import waiting  # noqa: E402
from test_layout import chrome  # noqa: E402,F401 (fixture)

PASS = [{"name": "tests", "status": "COMPLETED", "conclusion": "SUCCESS"}]
FAIL = [{"name": "tests", "status": "COMPLETED", "conclusion": "FAILURE"}]
RUNS = [{"name": "tests", "status": "IN_PROGRESS", "conclusion": ""}]
LINT = [{"name": "lint", "status": "COMPLETED", "conclusion": "SUCCESS"}]


def commit(folder, ci=True, job=""):
    """A commit of the reviewed work, with a workflow for PRs when `ci`. job: the CI test job that main names."""
    def git(*args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()
    if ci:
        (folder / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
        (folder / ".github" / "workflows" / "tests.yml").write_text("on: pull_request\n")
        git("add", ".github")
    if job:
        (folder / "AGENTS.md").write_text(f"## Checks\n- CI test job: `{job}`\n")
        git("add", "AGENTS.md")
    git("commit", "-q", "--allow-empty", "-m", "work")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    return git("rev-parse", "HEAD")


def draft(head, rows=(), **more):
    return other_pr(20, "work-a-1", isDraft=True, headRefOid=head, statusCheckRollup=list(rows), **more)


def managed(h, head, repo="app"):
    drafts.register(h.repos[repo].common, 20, "work-a-1", head)


def later(h, repo="app"):
    """10 minutes go by for the head that the app saw."""
    held = drafts.record(h.repos[repo].common, 20)
    drafts.save(h.repos[repo].common, 20, seen=[held["seen"][0], held["seen"][1] - drafts.NO_CHECKS_AFTER])


def part(h, card="app:pr-20"):
    """(the part of the window, its words). lists() also compares the JavaScript rules with the Python rules."""
    found = lists(h)
    every = [c for r in h.state for c in r["cards"]]
    name, _, why = waiting.place(cards(h)[card], every, [], [])
    assert card in found.get(name, []) or name in ("Row", "Working")
    return name, why


def readies(w):
    return [c[2] for c in w.calls("gh") if "ready" in c]


@needs_node
def test_a_draft_with_no_check_after_10_minutes_waits_for_the_owner_and_late_checks_clear_it(h, w):
    head = commit(w.app)
    managed(h, head)
    show(h, w, draft(head))
    assert part(h) == ("Drafts", "")
    later(h)
    show(h, w, draft(head))  # the clock is in the record, so a restart of the app keeps it
    assert part(h) == ("Tasks", drafts.NO_CHECKS)
    for words in ("GitHub did not start the checks", "GitHub Actions is on", "close the PR and open it again"):
        assert words in drafts.NO_CHECKS
    assert cards(h)["app:pr-20"]["url"].endswith("/pull/20") and readies(w) == []  # no check is never a pass
    said = h.agent("state", [])
    assert f"waits for the owner: app:pr-20" in said and drafts.NO_CHECKS in said
    show(h, w, draft(head, RUNS))
    assert part(h) == ("Drafts", "")
    assert not show(h, w, draft(head, PASS))["app:pr-20"]["pr"]["draft"] and readies(w) == ["20"]


@needs_node
def test_a_new_head_starts_the_10_minutes_again(h, w):
    head = commit(w.app)
    managed(h, head)
    show(h, w, draft(head))
    later(h)
    new = commit(w.app)
    drafts.save(h.repos["app"].common, 20, approved=new)
    show(h, w, draft(new))
    assert part(h) == ("Drafts", "")


def test_a_repo_with_no_ci_gets_ready_with_no_check(h, w):
    head = commit(w.app, ci=False)
    managed(h, head)
    assert not show(h, w, draft(head))["app:pr-20"]["pr"]["draft"]


@needs_node
@pytest.mark.parametrize("what, why", [
    ("unreviewed", "has no review of shipit"),
    ("no job", "the CI test job `unit` did not run"),
    ("ready fails", "GraphQL: you cannot. Mark the PR ready on GitHub"),
    ("failed", "a check failed"),
    ("conflict", "the app does not correct its conflict with main"),
])
def test_another_stuck_draft_waits_for_the_owner_with_its_reason(h, w, monkeypatch, what, why):
    head = commit(w.app, job="unit" if what == "no job" else "")
    managed(h, "f" * 40 if what == "unreviewed" else head)
    (w.app / ".git" / "shipit" / "wave-stop").touch()  # the owner pressed Stop: no agent corrects
    if what == "ready fails":
        monkeypatch.setenv("READY_NO", "you cannot")
    pr = draft(head, {"failed": FAIL, "no job": LINT, "conflict": []}.get(what, PASS), mergeable="CONFLICTING" if what == "conflict" else "MERGEABLE",
               author={"login": "me"})
    show(h, w, pr)
    if what in ("no job", "conflict"):
        later(h)
        show(h, w, pr)
    name, said = part(h)
    assert name == "Tasks" and why in said and "GitHub did not start" not in said
    assert why in h.agent("state", [])


@needs_node
def test_a_draft_that_the_owner_set_back_and_a_pr_with_no_record_do_not_change(h, w):
    head = commit(w.app)
    managed(h, head)
    drafts.save(h.repos["app"].common, 20, due=False)  # shipit marked it ready before
    show(h, w, draft(head, FAIL), other_pr(21, isDraft=True, statusCheckRollup=[]))
    assert part(h, "app:pr-21") == ("Drafts", "") and "stuck" not in cards(h)["app:pr-20"]["pr"]
    new = commit(w.app)  # a push of the owner does not take the draft away from them
    show(h, w, draft(new))
    assert part(h) == ("Drafts", "") and readies(w) == []


@needs_node
def test_a_repo_the_app_only_looks_at_has_the_same_rules_and_no_agent(h, w, bare):
    head = commit(bare)
    managed(h, head, "bare")
    show(h, w, in_bare(draft(head)), repo="bare")
    later(h, "bare")
    show(h, w, in_bare(draft(head)), repo="bare")
    assert part(h, "bare:pr-20") == ("Tasks", drafts.NO_CHECKS)
    show(h, w, in_bare(draft(head, FAIL)), repo="bare")
    assert part(h, "bare:pr-20") == ("Tasks", "a check failed")
    assert h.free == {} and h.red == []
    assert not show(h, w, in_bare(draft(head, PASS)), repo="bare")["bare:pr-20"]["pr"]["draft"] and readies(w) == ["20"]


def own_commit(folder):
    """A commit of the owner with new code. origin/main stays, so it is not the reviewed work."""
    (folder / "own.py").write_text("x = 1\n")
    subprocess.run(["git", "add", "own.py"], cwd=folder, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "own"], cwd=folder, check=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()


@needs_node
@pytest.mark.parametrize("record", ["marked ready now", "from before this change"])
def test_a_draft_set_back_with_a_new_commit_of_the_owner_stays_under_drafts(h, w, record):
    head = commit(w.app)
    managed(h, head)
    if record == "from before this change":
        drafts.save(h.repos["app"].common, 20, due=False)
    else:
        show(h, w, draft(head, PASS))  # the app marks it ready, and does not see it as a draft again before the push
    show(h, w, draft(own_commit(w.app), PASS))
    assert part(h) == ("Drafts", "") and "stuck" not in cards(h)["app:pr-20"]["pr"]


@needs_node
@pytest.mark.parametrize("case", ["unreviewed", "push never ended", "correction on a commit of the owner"])
def test_a_draft_that_the_owner_marked_ready_and_set_back_stays_under_drafts(h, w, case):
    head = commit(w.app)
    managed(h, head)
    show(h, w, draft(head))
    if case == "unreviewed":
        head = own_commit(w.app)
    elif case == "push never ended":
        push = drafts.pushing(w.app, h.repos["app"].common, "work-a-1", "a" * 40)
        push.__enter__()  # the run is killed here: nothing after this line runs
        show(h, w, draft(head, PASS))
        later(h)
        show(h, w, draft(head, PASS))
        assert part(h) == ("Tasks", drafts.NO_PUSH)
    else:
        head = own_commit(w.app)
        with drafts.pushing(w.app, h.repos["app"].common, "work-a-1", head, merged_into=head):
            pass
    show(h, w, {**draft(head, PASS), "isDraft": False})  # the owner marked it ready on GitHub
    show(h, w, draft(head, PASS))  # and set it back
    assert part(h) == ("Drafts", "") and "stuck" not in cards(h)["app:pr-20"]["pr"]
    if case == "push never ended":  # a merge of main after that is no new work
        with drafts.pushing(w.app, h.repos["app"].common, "work-a-1", "b" * 40, merged_into=head):
            pass
        show(h, w, draft("b" * 40, PASS))
        assert part(h) == ("Drafts", "") and readies(w) == []


@needs_node
def test_a_push_that_never_ended_gets_a_reason_after_10_minutes(h, w):
    head = commit(w.app)
    managed(h, head)
    show(h, w, draft(head, PASS))
    w.set_prs([other_pr(20, "work-a-1", headRefOid=head)])
    push = drafts.pushing(w.app, h.repos["app"].common, "work-a-1", "a" * 40)
    push.__enter__()  # the run is killed here: nothing after this line runs
    show(h, w, draft(head, PASS))
    assert part(h) == ("Drafts", "")
    later(h)
    show(h, w, draft(head, PASS))
    assert part(h) == ("Tasks", drafts.NO_PUSH) and readies(w) == ["20", "20"]  # ready, then the --undo of the push


@needs_node
@pytest.mark.parametrize("repo", ["app", "bare"])
def test_a_failed_check_with_no_steps_gets_a_reason_when_no_agent_comes(h, w, bare, repo):
    head = commit(w.app if repo == "app" else bare)
    managed(h, head, repo)
    (w.app / ".git" / "shipit" / "wave-stop").touch()
    rows = [{**FAIL[0], "detailsUrl": f"https://github.com/me/{repo}/actions/runs/1/job/2"}]
    pr = draft(head, rows, author={"login": "me"})
    pr = pr if repo == "app" else in_bare(pr)
    card = f"{repo}:pr-20"
    show(h, w, pr, repo=repo)
    later(h, repo)
    show(h, w, pr, repo=repo)
    assert part(h, card) == ("Tasks", drafts.UNKNOWN_CHECK)


def test_the_card_of_a_stuck_draft_gives_the_reason_and_a_link_to_the_pr(h, w, chrome):
    from playwright.sync_api import expect  # here: the other tests of this file run without playwright

    head = commit(w.app)
    managed(h, head)
    show(h, w, draft(head))
    later(h)
    show(h, w, draft(head))
    context = chrome.new_context(viewport={"width": 1400, "height": 900})
    try:
        page = context.new_page()
        page.goto(h.enter())
        page.get_by_text(cards(h)["app:pr-20"]["name"]).first.click()
        expect(page.get_by_text("Stuck draft:")).to_be_visible()
        expect(page.locator("p", has_text="Stuck draft:")).to_contain_text(drafts.NO_CHECKS)
        expect(page.get_by_role("link", name="Open the PR", exact=True)).to_have_attribute("href", cards(h)["app:pr-20"]["url"])
        expect(page.get_by_text("No checks", exact=True)).to_be_visible()
    finally:
        context.close()
