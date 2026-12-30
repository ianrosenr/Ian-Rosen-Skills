"""Free tests for comment mode of skills/shipit/build.py. Run: uv run --with pytest pytest tests/test_build_comments.py"""
import json

import pytest

from build_world import BUG, CLEAN, CODE, World, found

THREADS = [
    {"id": "t1", "isResolved": False, "path": "src/a.py", "line": 1, "comments": {"nodes": [{"author": {"login": "o"}, "body": "rename it"}]}},
    {"id": "t2", "isResolved": False, "path": "src/a.py", "line": 2, "comments": {"nodes": [{"author": None, "body": "why?"}]}},
    {"id": "t3", "isResolved": True, "path": "src/a.py", "line": 3, "comments": {"nodes": []}},
]
BODY = "## Summary\nThe app has x.\n\n## Proof\n\n### old\n```\n## not a heading\n```\n\n## Before you merge\n- an earlier line\n\nCloses #7\n\n## Learn\nkeep me\n"
CHANGED = {"id": "t1", "action": "changed", "reply": "Renamed."}
ANSWERED = {"id": "t2", "action": "answered", "reply": "Because."}


def comments(*entries, files={"src/a.py": "new\n"}, **more):
    return {"files": files, "answer": {"status": "done", "comments": list(entries), **more}}


@pytest.fixture
def world(tmp_path):
    def make(cfg):
        w = World(tmp_path, cfg)
        (w.app / "IMPLEMENTME.md").unlink()
        (w.app / "src").mkdir()
        (w.app / "src" / "a.py").write_text("x\n")
        w.git("add", ".")
        w.git("commit", "-q", "-m", "T-1: done")
        w.git("push", "-q", "-u", "origin", "t-1-x")
        w.pushed = w.git("rev-parse", "HEAD")
        w.git("checkout", "-q", "main")
        w.gh(threads=THREADS, prs=[{"number": 20, "url": "u", "headRefName": "t-1-x", "title": "T-1: Add x", "body": BODY, "state": "OPEN"}])
        return w

    return make


def run(w, k=1):
    return w.build("20", run_dir=w.R / f"comments-{k}")


def remote(w):
    return w.git("rev-parse", "t-1-x", cwd=w.tmp / "app.git")


def test_comments_are_changed_answered_pushed_and_never_resolved(world):
    w = world({"impl-1": comments(CHANGED, ANSWERED), "review-1": CLEAN})
    r = run(w)
    assert r["state"] == "pr" and r["mode"] == "comments (PR #20)" and remote(w) == w.git("rev-parse", "HEAD") != w.pushed
    sha = remote(w)[:7]
    assert w.gh()["replies"] == [["t1", f"Renamed.\n\nChanged in {sha}."], ["t2", "Because."]]
    body = w.pr()["body"]
    assert "I ran a." in body and "### old" not in body and body.startswith("## Summary\nThe app has x.") and body.endswith("Closes #7\n\n## Learn\nkeep me\n")
    assert "## Proof: a real run\nI ran a." in body and "## Before you merge\n- an earlier line\n- Nothing is deleted.\n\nCloses #7" in body
    assert (w.R / "comments-1" / "proof-check.md").exists()
    given = json.loads((w.R / "comments-1" / "comments.json").read_text())
    assert [t["id"] for t in given["threads"]] == ["t1", "t2"] and "resolve" not in (w.tmp / "gh.jsonl").read_text().replace("isResolved", "")
    prompt = w.calls()[0]["prompt"]  # only what the PR says: never a hint how to solve a comment
    assert f"out: {w.R}/comments-1/impl-1.json" in prompt and "why" not in prompt.split("<comments>")[0]
    assert "- thread t1 (changed): Renamed." in w.calls()[1]["prompt"]  # the reviewer must judge the replies


def test_a_proposal_and_an_answer_need_no_commit(world):
    w = world({"impl-1": comments({"id": "t1", "action": "proposed", "reply": "I propose y."}, ANSWERED, files={}), "review-1": {"answer": {"verdict": "clean"}}})
    r = run(w)
    assert r["state"] == "pr" and r["checks"] == "checks: not checked (no new commit)" and remote(w) == w.pushed
    assert w.gh()["replies"][0] == ["t1", "I propose y."] and w.pr()["body"] == BODY


def test_changed_with_no_commit_is_an_error(world):
    w = world({"impl-1": comments(CHANGED, files={})})
    assert run(w)["state"] == "failing" and "replies" not in w.gh()


def test_a_fix_can_replace_a_reply(world):
    w = world({"impl-1": comments(CHANGED, ANSWERED), "review-1": found(BUG), "impl-2": comments({**CHANGED, "reply": "Renamed in all files."}, files={"src/a.py": "newer\n"}), "review-2": CLEAN})
    assert run(w)["state"] == "pr" and [x[1].split("\n")[0] for x in w.gh()["replies"]] == ["Renamed in all files.", "Because."]


def test_a_comment_that_nobody_addressed_goes_back(world):
    w = world({"impl-1": comments(CHANGED), "review-1": {"answer": {**CLEAN["answer"], "comments_unaddressed": [{"id": "t2", "why": "no reply"}]}}, "impl-2": comments(ANSWERED, files={}), "review-2": CLEAN})
    assert run(w)["state"] == "pr" and len(w.gh()["replies"]) == 2
    assert "t2" in (w.R / "comments-1" / "findings-review-1.json").read_text()


@pytest.mark.parametrize("cfg, state", [
    ({"impl-1": comments(CHANGED), "review-1": found(BUG), "impl-2": comments(files={"src/a.py": "2\n"}), "review-2": found(BUG), "impl-3": comments(files={"src/a.py": "3\n"}), "review-3": found(BUG)}, "not clean"),
    ({"impl-1": {**CODE, "files": {}, "answer": {"status": "andon", "andon": {"question": "Which?"}}}}, "andon"),
])
def test_no_push_and_no_reply_when_the_run_is_not_clean(world, cfg, state):
    w = world(cfg)
    assert run(w)["state"] == state and remote(w) == w.pushed and "replies" not in w.gh() and w.pr()["body"] == BODY


def test_the_next_run_puts_commits_that_no_reviewer_accepted_on_an_old_branch(world):
    w = world({"impl-1": {**comments(CHANGED), "answer": {"status": "failing"}}})
    assert run(w)["state"] == "failing"
    left = w.git("rev-parse", "HEAD")
    w.cfg({"impl-1": comments(CHANGED, ANSWERED, files={"src/a.py": "right\n"}), "review-1": CLEAN})
    r = run(w, 2)
    assert r["state"] == "pr" and w.git("rev-parse", r["old_branches"][0]) == left and w.git("log", "--format=%s", f"{w.pushed}..HEAD") == "impl-1"


def test_a_reply_that_failed_is_sent_one_time_at_the_next_start(world):
    w = world({"impl-1": comments(CHANGED, ANSWERED), "review-1": CLEAN})
    w.gh(fail=[["thread=t2"]])
    assert run(w)["state"] == "failed" and len(w.gh()["replies"]) == 1
    w.gh(fail=[])
    assert run(w)["state"] == "pr" and [x[0] for x in w.gh()["replies"]] == ["t1", "t2"] and w.labels() == ["impl-1", "review-1"]


def test_the_text_of_a_review_is_a_comment_too(world):
    w = world({"impl-1": comments({"id": "review", "action": "answered", "reply": "Thanks."}, files={}), "review-1": {"answer": {"verdict": "clean"}}})
    w.gh(threads=[], reviews=[{"body": "old"}, {"body": "Looks good, but why x?"}, {"body": ""}])
    assert run(w)["state"] == "pr" and w.gh()["comments"] == ["Thanks."]
    assert json.loads((w.R / "comments-1" / "comments.json").read_text())["review"]["body"] == "Looks good, but why x?"


@pytest.mark.parametrize("change, why", [
    (lambda w: w.gh(threads=[]), "no open review comment"),
    (lambda w: w.gh(prs=[{**w.pr(), "state": "MERGED"}]), "not an open PR"),
    (lambda w: w.gh(prs=[{**w.pr(), "title": "Fix"}]), "not an open PR of an item"),
    (lambda w: w.gh(prs=[{**w.pr(), "headRefName": "other/branch"}]), "the branch other/branch of PR #20 is not a branch t-<n>-..."),  # push() refuses it, so no agent runs first
    (lambda w: (w.app / "README.md").write_text("mine\n"), "not committed"),
])
def test_a_comment_run_that_cannot_start_changes_nothing(world, change, why):
    w = world({})
    change(w)
    assert run(w) == {} and why in w.out and not w.calls() and remote(w) == w.pushed


def test_commits_of_the_owner_are_never_moved(world):
    w = world({})
    w.git("checkout", "-q", "t-1-x")
    w.git("commit", "-q", "--allow-empty", "-m", "mine")
    assert run(w) == {} and "not on GitHub" in w.out and w.git("log", "-1", "--format=%s") == "mine"


def test_a_comment_run_with_no_issue_names_the_stored_full_check(world):
    w = world({"impl-1": comments(CHANGED, ANSWERED), "review-1": CLEAN})
    w.gh(prs=[{**w.pr(), "body": "## Summary\ns\n"}])
    w.R.mkdir(parents=True)
    (w.R / "state.json").write_text('{"pr": "20"}')
    (w.R / "proof-check.md").write_text("check")
    run(w)
    assert f"The full check of an earlier run of this PR: `{(w.R / 'proof-check.md').resolve()}`" in w.calls()[0]["prompt"]
