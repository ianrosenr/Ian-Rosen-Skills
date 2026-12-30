"""Free tests for skills/shipit/plan_pr.py, with a fake `gh`. Run: uv run --with pytest pytest -q tests/test_plan_pr.py"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import holds  # noqa: E402
import plan_pr  # noqa: E402

# The fake gh writes each call to gh.log. checks.json holds the answer of `gh pr checks`. merge-fails makes `gh pr merge` fail.
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
tmp = Path(os.environ["FAKE"])
a = sys.argv[1:]
with (tmp / "gh.log").open("a") as f:
    f.write(json.dumps(a) + "\n")
if a[:2] == ["pr", "checks"]:
    print((tmp / "checks.json").read_text())
elif a[:2] == ["pr", "list"]:
    print((tmp / "prs.json").read_text())
elif a[:2] == ["pr", "merge"]:
    if (tmp / "merge-fails").exists():
        sys.exit("a review is required")
    (tmp / "merged").touch()
elif a[:2] == ["pr", "view"] and a[-1] == "mergeable":
    print(json.dumps({"mergeable": "CONFLICTING"}))
elif a[:2] == ["pr", "view"]:
    print("MERGED" if (tmp / "merged").exists() else "OPEN")
'''


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """An app repo with a CI workflow, the fake gh first on PATH, and passing checks."""
    app = tmp_path / "app"
    (app / ".github" / "workflows").mkdir(parents=True)
    (app / ".github" / "workflows" / "ci.yml").write_text("on: pull_request\n")
    subprocess.run(["git", "init", "-q"], cwd=app, check=True)
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "gh").write_text(FAKE_GH)
    (tmp_path / "bin" / "gh").chmod(0o755)
    (tmp_path / "checks.json").write_text(json.dumps([{"name": "ci", "bucket": "pass", "link": ""}]))
    monkeypatch.setenv("FAKE", str(tmp_path))
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:{os.environ['PATH']}")
    return app


def pr(*paths):
    return {"number": 7, "headRefOid": "abc", "files": [{"path": p} for p in paths]}


def calls(app, *start):
    log = app.parent / "gh.log"
    rows = [json.loads(r) for r in log.read_text().splitlines()] if log.exists() else []
    return [r for r in rows if r[:len(start)] == list(start)]


def test_plan_text_is_plan_md_docs_readmes_and_the_root_agents_md_and_claude_md():
    assert all(map(plan_pr.plan_file, ["plan.md", "docs/adr/0052-x.md", "docs/waves.html", "src/app/README.md", "AGENTS.md", "CLAUDE.md"]))
    assert not any(map(plan_pr.plan_file, ["src/app/main.py", "content_creation_video.txt", "src/AGENTS.md", "src/CLAUDE.md", "src/worker/jobs/idea_chat/SKILL.md", ".github/workflows/ci.yml"]))


def test_a_plan_pr_with_passing_checks_merges_as_a_squash_for_its_reviewed_head(repo):
    assert plan_pr.merge(pr("plan.md", "docs/adr/0052-x.md", "AGENTS.md"), repo, timeout=0) == (True, "#7")
    assert calls(repo, "pr", "merge") == [["pr", "merge", "7", "--squash", "--delete-branch", "--match-head-commit", "abc"]]


@pytest.mark.parametrize("hold, more", [({"pr": 7}, {}), ({"branch": "work-x-1"}, {"headRefName": "work-x-1"})])
def test_a_held_plan_pr_does_not_merge(repo, hold, more):
    holds.save(repo / ".git", [{**hold, "reason": "old length", "after": "", "id": 1}])
    assert plan_pr.merge({**pr("plan.md"), **more}, repo, timeout=0) == (False, "#7: on hold: old length")
    assert not calls(repo, "pr", "merge")


def test_a_pr_from_a_fork_never_merges_alone(repo):
    """Anyone can open one, also with the branch name and the code of a held PR."""
    fork = {**pr("plan.md"), "headRefName": "docs-x", "isCrossRepository": True}
    assert plan_pr.merge_open([fork, {**fork, "headRefName": "plan-chunk-3"}], "", repo) == ([], False)
    (repo.parent / "prs.json").write_text(json.dumps([{**pr("plan.md"), "isCrossRepository": True}]))
    assert plan_pr.merge_chunk(3, repo, timeout=0)[0] is False
    assert plan_pr.merge(fork, repo, timeout=0) == (False, "#7 is from a fork") and not calls(repo, "pr", "merge")


@pytest.mark.parametrize("record", [{"push": "work-x-1"}, {"push": "other", "pr": "7"}], ids=["by its branch", "by its number"])
def test_a_pr_that_the_local_record_marks_as_unread_never_merges_alone(repo, record):
    place = repo / ".git" / "shipit" / "work" / "x"
    place.mkdir(parents=True)
    (place / "work.json").write_text(json.dumps({"unreviewed": True, **record}))
    open_pr = {**pr("docs/x.md"), "number": 7, "headRefName": "work-x-1", "body": "## Reviews\n"}
    assert plan_pr.merge_open([open_pr], "", repo) == ([], False) and not calls(repo, "pr", "merge")


def test_a_pr_that_no_reviewer_read_never_merges_alone(repo):
    unread = {**pr("docs/x.md"), "headRefName": "work-x-1", "body": "## Reviews\n- No reviewer read this change, and no security review ran. Why: only documentation changed.\n"}
    assert plan_pr.merge_open([unread], "", repo) == ([], False) and not calls(repo, "pr", "merge")


def test_a_code_file_failed_checks_or_the_off_file_leave_the_pr_for_the_owner(repo):
    ok, why = plan_pr.merge(pr("plan.md", "src/app/main.py"), repo, timeout=0)
    assert not ok and "src/app/main.py" in why
    (repo.parent / "checks.json").write_text(json.dumps([{"name": "ci", "bucket": "fail", "link": "L"}]))
    ok, why = plan_pr.merge(pr("plan.md"), repo, timeout=0)
    assert not ok and "checks: failed: ci L" in why
    (repo.parent / "checks.json").write_text(json.dumps([{"name": "ci", "bucket": "pending", "link": ""}]))
    assert not plan_pr.merge(pr("plan.md"), repo, timeout=0)[0]
    (repo.parent / "checks.json").write_text(json.dumps([{"name": "ci", "bucket": "pass", "link": ""}]))
    (repo / ".git" / "irs-owner-merges").touch()
    ok, why = plan_pr.merge(pr("plan.md"), repo, timeout=0)
    assert not ok and "auto-merge is off" in why
    assert not calls(repo, "pr", "merge")


def test_a_plan_pr_with_a_conflict_is_not_merged(repo, monkeypatch):
    monkeypatch.setattr("checks.INTERVAL", 0)
    (repo.parent / "checks.json").write_text("[]")
    ok, why = plan_pr.merge(pr("plan.md"), repo, timeout=60)
    assert not ok and "conflict with main" in why and not calls(repo, "pr", "merge")


def test_a_refused_merge_is_reported_and_a_merge_with_a_failed_branch_delete_counts(repo):
    (repo.parent / "merge-fails").touch()
    ok, why = plan_pr.merge(pr("plan.md"), repo, timeout=0)
    assert not ok and "a review is required" in why
    (repo.parent / "merged").touch()  # GitHub merged it; only the delete of the local branch failed
    assert plan_pr.merge(pr("plan.md"), repo, timeout=0) == (True, "#7")


def test_a_fork_pr_another_base_or_another_head_is_not_merged(repo, monkeypatch):
    fork, other = {**pr("plan.md"), "isCrossRepository": True}, {**pr("plan.md"), "baseRefName": "dev"}
    monkeypatch.setattr(plan_pr, "gh", lambda cwd, *a: (0, json.dumps([fork, other])))
    assert plan_pr.merge_chunk(4, repo) == (False, "no open PR for the branch plan-chunk-4")
    monkeypatch.setattr(plan_pr, "gh", lambda cwd, *a: (0, json.dumps([pr("plan.md")])))
    ok, why = plan_pr.merge_chunk(4, repo, head="def")
    assert not ok and "same last commit" in why


def test_merge_chunk_finds_the_open_pr_of_the_plan_branch(repo):
    (repo.parent / "prs.json").write_text("[]")
    assert plan_pr.merge_chunk(4, repo, timeout=0) == (False, "no open PR for the branch plan-chunk-4")
    (repo.parent / "prs.json").write_text(json.dumps([pr("plan.md")]))
    assert plan_pr.merge_chunk(4, repo, timeout=0) == (True, "#7")
    assert calls(repo, "pr", "list")[0][:6] == ["pr", "list", "--state", "open", "--head", "plan-chunk-4"]
