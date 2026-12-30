"""Free tests for skills/shipit/drafts.py: a PR of shipit is a draft until its reviews and checks pass. Real git with a remote in a temporary folder, a false gh and false agents.
Run: uv run --with pytest pytest tests/test_drafts.py"""
import shutil
import sys

import pytest

from build_world import CLEAN, CODE, SHIPIT, World
from test_build_comments import BODY, CHANGED, THREADS, comments
from test_work import TASK, Chat

sys.path.insert(0, str(SHIPIT))
import drafts  # noqa: E402
import worktrees  # noqa: E402
from shell import Stop  # noqa: E402

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")


def common(w):
    return w.app / ".git"


def state(w):
    """[[draft, the commit that GitHub had then]] for each change of the draft state."""
    return w.gh().get("drafted", [])


def look(w):
    """What the next look of shipit or of shipit home does."""
    prs = [{"number": p["number"], "isDraft": p["isDraft"]} for p in w.gh()["prs"]]
    drafts.promote_all(w.app, common(w), prs)


def use(monkeypatch, w):
    for k, v in w.env.items():
        monkeypatch.setenv(k, v)


def open_pr(w, managed=True):
    """The branch t-1-x with one commit on GitHub, and its ready PR 20. managed: shipit made it."""
    (w.app / "src").mkdir(exist_ok=True)
    (w.app / "src" / "a.py").write_text("x\n")
    w.git("add", "src")
    w.git("commit", "-q", "-m", "T-1: done")
    w.git("push", "-q", "-u", "origin", "t-1-x")
    head = w.git("rev-parse", "HEAD")
    w.gh(prs=[{"number": 20, "url": "u", "headRefName": "t-1-x", "title": "T-1: Add x", "body": BODY, "state": "OPEN", "isDraft": False}], drafted=[])
    if managed:
        drafts.register(common(w), 20, "t-1-x", head)
        drafts.save(common(w), 20, due=False)  # shipit marked it ready before
    return head


def move_main(w):
    w.git("checkout", "-q", "main")
    (w.app / "README.md").write_text("main moved\n")
    w.git("commit", "-q", "-am", "main")
    w.git("push", "-q", "origin", "main")


@needs_node
def test_a_pr_stays_a_draft_until_its_checks_pass_and_the_owner_can_set_it_back(tmp_path, monkeypatch):
    w = World(tmp_path, {"impl-1": CODE, "review-1": CLEAN})
    w.gh(ci="fail")
    assert w.build()["state"] == "pr", w.out
    assert "--draft" in w.gh_calls("pr", "create")[0] and w.pr()["isDraft"] and not state(w)
    use(monkeypatch, w)
    w.gh(ci="pending")
    look(w)
    assert w.pr()["isDraft"]
    w.gh(ci="pass")
    look(w)
    assert not w.pr()["isDraft"] and len(state(w)) == 1
    w.gh(prs=[{**w.pr(), "isDraft": True}])  # the owner sets it back
    look(w)
    assert w.pr()["isDraft"] and len(state(w)) == 1


@needs_node
def test_a_second_change_of_a_work_chat_makes_the_pr_a_draft_before_the_push(tmp_path, monkeypatch):
    c = Chat(tmp_path, {"impl-1": CODE, "review-1": CLEAN})
    assert c.work()["state"] == "pr", c.out
    first = c.pushed()
    use(monkeypatch, c)
    look(c)  # a build of a work chat does not wait for the checks: the app makes the PR ready
    assert state(c) == [[False, first]]
    c.cfg({"impl-1": {"files": {"src/b.py": "b\n"}}, "review-1": CLEAN})
    assert c.work(TASK.replace("# The app says x", "# Also b"))["state"] == "pr", c.out
    look(c)
    assert state(c) == [[False, first], [True, first], [False, c.pushed()]] and c.pushed() != first


@needs_node
@pytest.mark.parametrize("managed", [True, False])
def test_comment_mode_changes_the_draft_state_only_of_a_managed_pr(tmp_path, monkeypatch, managed):
    w = World(tmp_path, {"impl-1": comments(CHANGED), "review-1": CLEAN})
    use(monkeypatch, w)
    (w.app / "IMPLEMENTME.md").unlink()
    old = open_pr(w, managed)
    w.git("checkout", "-q", "main")
    w.gh(threads=THREADS)
    assert w.build("20", run_dir=w.R / "comments-1")["state"] == "pr", w.out
    new = w.git("rev-parse", "t-1-x", cwd=w.tmp / "app.git")
    assert new != old and state(w) == ([[True, old], [False, new]] if managed else []) and not w.pr()["isDraft"]


@pytest.mark.parametrize("approved", [True, False])
def test_a_merge_of_main_makes_the_pr_a_draft_until_the_checks_pass_again(tmp_path, monkeypatch, approved):
    w = World(tmp_path, {})
    use(monkeypatch, w)
    old = open_pr(w)
    if not approved:
        drafts.save(common(w), 20, approved="f" * 40)  # the head is not a commit that shipit reviewed
    move_main(w)
    w.gh(ci="pending")
    assert worktrees.update_branch(w.app, tmp_path / "app-worktrees" / "update-T-1", "t-1-x") is None
    assert w.pr()["isDraft"] and state(w) == [[True, old]]
    w.gh(ci="pass")
    look(w)
    assert w.pr()["isDraft"] is not approved


def test_a_push_that_fails_leaves_the_pr_as_it_was(tmp_path, monkeypatch):
    w = World(tmp_path, {})
    use(monkeypatch, w)
    old = open_pr(w)
    with pytest.raises(RuntimeError), drafts.pushing(w.app, common(w), "t-1-x", "a" * 40):
        raise RuntimeError("GitHub did not take it")
    look(w)
    assert not w.pr()["isDraft"] and drafts.record(common(w), 20)["approved"] == old


def run_of(conclusion, start, end):
    return {"name": "proof", "workflowName": "proof", "conclusion": conclusion, "startedAt": f"2026-12-29T10:{start}:00Z", "completedAt": f"2026-12-29T10:{end}:00Z"}


@pytest.mark.parametrize("runs, ok", [
    ([run_of("CANCELLED", "00", "02"), run_of("SUCCESS", "01", "03")], True),  # cancel-in-progress
    ([run_of("FAILURE", "00", "01"), run_of("SUCCESS", "02", "03")], True),  # it ran again
    ([run_of("SUCCESS", "00", "01"), run_of("FAILURE", "02", "03")], False),
    ([run_of("FAILURE", "00", "03"), run_of("SKIPPED", "01", "02")], False),  # two runs at the same time: push and pull_request
    ([run_of("SKIPPED", "00", "01")], True),
])
def test_only_the_newest_run_of_a_check_counts_and_a_skipped_check_passes(tmp_path, runs, ok):
    assert drafts.passed(tmp_path, {"statusCheckRollup": runs, "headRefOid": "a" * 40}) is ok


def merge_on_github(w, extra=None):
    """The owner merges main in the branch, and pushes it without shipit. extra: a file that the same commit changes."""
    w.git("checkout", "-q", "t-1-x")
    w.git("merge", "-q", "--no-commit", "--no-ff", "main")
    if extra:
        (w.app / extra).write_text("other\n")
        w.git("add", extra)
    w.git("commit", "-q", "-m", "Merge main")
    w.git("push", "-q", "origin", "t-1-x")


@pytest.mark.parametrize("extra", [None, "src/a.py"])
def test_a_merge_of_main_by_the_owner_keeps_the_review_only_with_no_other_change(tmp_path, monkeypatch, extra):
    w = World(tmp_path, {})
    use(monkeypatch, w)
    open_pr(w)
    w.gh(prs=[{**w.pr(), "isDraft": True}], ci="pass")
    drafts.save(common(w), 20, due=True)
    move_main(w)
    merge_on_github(w, extra)
    move_main_again(w)  # main moves after that merge
    look(w)
    assert w.pr()["isDraft"] is bool(extra)


def move_main_again(w):
    w.git("checkout", "-q", "main")
    (w.app / "README.md").write_text("main moved again\n")
    w.git("commit", "-q", "-am", "main again")
    w.git("push", "-q", "origin", "main")


def test_a_merge_of_main_keeps_the_draft_that_the_owner_set(tmp_path, monkeypatch):
    w = World(tmp_path, {})
    use(monkeypatch, w)
    open_pr(w)
    w.gh(prs=[{**w.pr(), "isDraft": True}], ci="pass")
    move_main(w)
    assert worktrees.update_branch(w.app, tmp_path / "app-worktrees" / "update-T-1", "t-1-x") is None
    look(w)
    assert w.pr()["isDraft"] and not state(w)
    assert drafts.record(common(w), 20)["approved"] == w.git("rev-parse", "t-1-x", cwd=w.tmp / "app.git")  # a later change keeps its review


@pytest.mark.parametrize("stop", [KeyboardInterrupt, Stop])
@pytest.mark.parametrize("retry", [True, False])
def test_a_run_that_stops_after_github_took_the_push_still_marks_the_pr_ready(tmp_path, monkeypatch, stop, retry):
    w = World(tmp_path, {})
    use(monkeypatch, w)
    open_pr(w)
    (w.app / "src" / "a.py").write_text("new\n")
    w.git("commit", "-q", "-am", "new")
    new = w.git("rev-parse", "HEAD")
    with pytest.raises(stop), drafts.pushing(w.app, common(w), "t-1-x", new):
        w.git("push", "-q", "origin", "t-1-x")
        raise stop("stopped")
    if retry:
        drafts.pushed(common(w), "t-1-x", new)  # build.py finds the commit on GitHub
    w.gh(ci="pass")
    look(w)
    assert not w.pr()["isDraft"] and drafts.record(common(w), 20)["approved"] == new


def test_a_pr_that_shipit_did_not_make_is_never_touched(tmp_path, monkeypatch):
    w = World(tmp_path, {})
    use(monkeypatch, w)
    open_pr(w, managed=False)
    w.gh(prs=[{**w.pr(), "isDraft": True}])
    look(w)
    with drafts.pushing(w.app, common(w), "t-1-x", "a" * 40):
        pass
    assert w.pr()["isDraft"] and not state(w) and not (w.tmp / "gh.jsonl").exists()


@needs_node
def test_a_repo_where_github_refuses_drafts_gets_a_normal_pr_and_a_note(tmp_path):
    w = World(tmp_path, {"impl-1": CODE, "review-1": CLEAN})
    w.gh(no_drafts=True)
    assert w.build()["state"] == "pr", w.out
    assert not w.pr()["isDraft"] and not state(w) and "refuses a draft PR" in (w.R / "report.md").read_text()


@pytest.mark.parametrize("workflow", ["on: pull_request\n", None])
def test_with_no_reported_check_only_a_repo_with_no_ci_is_ready(tmp_path, workflow):
    w = World(tmp_path, {})
    if not workflow:
        w.git("rm", "-q", "-r", ".github")
        w.git("commit", "-q", "-m", "no CI")
    assert drafts.passed(w.app, {"statusCheckRollup": [], "headRefOid": w.git("rev-parse", "HEAD")}) is (workflow is None)
    assert not drafts.passed(w.app, {"statusCheckRollup": [], "headRefOid": "f" * 40})


def test_a_merge_of_main_keeps_the_draft_that_the_owner_set_after_a_push_that_failed(tmp_path, monkeypatch):
    w = World(tmp_path, {})
    use(monkeypatch, w)
    open_pr(w)
    move_main(w)
    hook = w.tmp / "app.git" / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    folder = tmp_path / "app-worktrees" / "update-T-1"
    with pytest.raises(Stop):
        worktrees.update_branch(w.app, folder, "t-1-x")
    look(w)
    assert not w.pr()["isDraft"]
    hook.unlink()
    w.gh(prs=[{**w.pr(), "isDraft": True}], ci="pass")  # the owner sets it back
    assert worktrees.update_branch(w.app, folder, "t-1-x") is None
    look(w)
    assert w.pr()["isDraft"]
