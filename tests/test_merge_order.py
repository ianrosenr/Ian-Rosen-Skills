"""The order of the PR cards of shipit home, when one PR must be merged before another (home/merge_order.py)."""
import home_world  # noqa: F401  (puts home/ on the path)
import pytest
import conflicts
import merge_order
import repos
import waiting

PLAN = """# Plan
### Chunk 1: Base | status: ready
- [ ] T-1: One | done: a (after: none)
- [ ] T-2: Two | done: b
- [ ] T-3: Three | done: c
- [ ] T-4: Four | done: d (after: none)
"""


def pr(number, branch="", base="main", body="", fork=False):
    return {"number": number, "title": f"PR {number}", "url": f"https://github.com/me/app/pull/{number}", "headRefName": branch or f"b{number}", "baseRefName": base, "headRefOid": "abc",
            "additions": 1, "deletions": 0, "changedFiles": 1, "mergeable": "MERGEABLE", "statusCheckRollup": [], "body": body, "isDraft": False, "isCrossRepository": fork}


@pytest.fixture
def app(tmp_path, monkeypatch):
    """app(prs, rows) -> the look of one repo after join_prs."""
    monkeypatch.setattr(repos, "github_name", lambda folder: "me/app")
    (tmp_path / "plan.md").write_text(PLAN)
    repo = repos.Repo(tmp_path)

    def look(prs, rows=(), conflict=False, at_prepare=None, at_apply=None):
        # at_prepare, at_apply: the PRs that a refresh in another thread gives the repo before that step
        repo.prs = prs
        out = {"name": repo.name, "plan": True, "rows": [dict(r) for r in rows], "cards": []}
        looks = repos.join_prs([out], [repo])
        repo.prs = prs if at_prepare is None else at_prepare
        prepared = merge_order.prepare(looks, [repo], repos.ITEM_BRANCH, repos.default_branch)
        repo.prs = repo.prs if at_apply is None else at_apply
        if conflict:
            correction = conflicts.Conflicts(tmp_path / "corrections", lambda *_: None)
            correction.me = "me"
            correction.show(looks, [repo], [], set())
        return merge_order.apply(looks, prepared)[0]

    return look


def order(look):
    return [(c["pr"]["number"], c.get("order", "")) for c in look["cards"]]


def test_a_stacked_pr_is_below_its_base(app):
    look = app([pr(2, base="b1"), pr(9), pr(1)])
    assert order(look) == [(9, ""), (1, ""), (2, "Merge #1 first")]
    assert look["cards"][2]["first"] == [{"label": "#1", "url": "https://github.com/me/app/pull/1"}]


def test_a_base_from_a_fork_or_the_default_branch_makes_no_order(app):
    assert order(app([pr(2, base="b1"), pr(1, fork=True)])) == [(2, ""), (1, "")]
    assert order(app([pr(2), pr(1, branch="main", base="release")])) == [(2, ""), (1, "")]


def test_plan_items_follow_their_dependencies_also_through_other_items(app):
    # T-2 depends on the item above it, and T-3 on T-2. T-2 has no PR, so T-3 names T-1.
    prs = [pr(13, "t-3-c"), pr(14, "t-4-d"), pr(11, "t-1-a")]
    assert order(app(prs)) == [(14, ""), (11, ""), (13, "Merge #11 first")]
    # Only the nearest one is named.
    assert order(app([pr(13, "t-3-c"), pr(12, "t-2-b"), pr(11, "t-1-a")])) == [(11, ""), (12, "Merge #11 first"), (13, "Merge #12 first")]


def test_a_pr_of_an_item_that_works_keeps_its_card_and_its_place(app):
    look = app([pr(13, "t-3-c"), pr(12, "t-2-b"), pr(11, "t-1-a")], rows=[{"item": "T-2", "name": "Two", "group": "works"}])
    assert order(look) == [(11, ""), (12, "Merge #11 first"), (13, "Merge #12 first")]


@pytest.mark.parametrize("body", ["Merge after: #1", "Text.\r\n- Merge after: #1\r\n", "Merge after: #1 (the API)"])
def test_the_line_in_the_text_makes_an_order(app, body):
    assert order(app([pr(2, body=body), pr(1)])) == [(1, ""), (2, "Merge #1 first")]


@pytest.mark.parametrize("body", ["```\nMerge after: #1\n```", "Do not Merge after: #1", "  Merge after: #1", "Merge after: 1", "Merge after: #1a", "Merge after: #99", "Merge after: #2"])
def test_no_order(app, body):
    assert order(app([pr(2, body=body), pr(1)])) == [(2, ""), (1, "")]


def test_two_prs_first(app):
    assert order(app([pr(3, body="Merge after: #2\nMerge after: #1"), pr(2), pr(1)]))[-1] == (3, "Merge #1 and #2 first")


def test_a_circle_keeps_each_card(app):
    # 3 waits for the circle of 1 and 2, so it is below both.
    look = app([pr(3, body="Merge after: #1"), pr(1, body="Merge after: #2"), pr(4), pr(2, body="Merge after: #1")])
    assert order(look) == [(1, "Merge #2 first"), (4, ""), (2, "Merge #1 first"), (3, "Merge #1 first")]


def test_the_state_line_says_which_pr_is_first(app):
    look = app([pr(2, base="b1"), pr(1)])
    first, second = (waiting.card_line(c, look["cards"], [], []) for c in look["cards"])
    assert "Merge" not in first and f"{look['cards'][1]['url']} (Merge #1 first) checks none" in second


def test_a_long_number_makes_no_order(app):
    assert order(app([pr(2, body="Merge after: #1" + "0" * 5000), pr(1)])) == [(2, ""), (1, "")]


@pytest.mark.parametrize("kind", [conflicts.QUESTION, conflicts.FAILED])
def test_a_conflict_card_added_after_join_has_order(app, monkeypatch, kind):
    monkeypatch.setattr(conflicts.Conflicts, "about", lambda *args: (kind, "A question"))
    p = pr(8, "t-3-search", body="Merge after: #7")
    p.update(mergeable="CONFLICTING", author={"login": "me"})
    look = app([p, pr(9, base="t-3-search"), pr(7), pr(11, "t-1-a")],
               rows=[{"item": "T-3", "group": "works"}], conflict=True)
    assert order(look) == [(7, ""), (11, ""), (8, "Merge #7 and #11 first"), (9, "Merge #8 first")]
    assert look["cards"][2]["first"][0]["url"] == "https://github.com/me/app/pull/7"


def test_a_pr_that_closes_during_a_look_keeps_its_card(app):
    look = app([pr(12, "t-2-b"), pr(11, "t-1-a")], at_prepare=[pr(11, "t-1-a")])
    assert order(look) == [(12, ""), (11, "")]


@pytest.mark.parametrize("step", ["at_prepare", "at_apply"])
def test_a_pr_that_is_new_during_a_look_has_a_card_with_no_order(app, monkeypatch, step):
    monkeypatch.setattr(conflicts.Conflicts, "about", lambda *args: (conflicts.QUESTION, "A question"))
    new = {**pr(11, body="Merge after: #7"), "mergeable": "CONFLICTING", "author": {"login": "me"}}
    look = app([pr(7)], conflict=True, **{step: [pr(7), new]})
    assert [c["pr"]["number"] for c in look["cards"]] == [7, 11]
