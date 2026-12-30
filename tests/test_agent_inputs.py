"""Free tests for the scripts that find the facts for an agent before it starts. Run: uv run --with pytest pytest tests/test_agent_inputs.py"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import agent_input  # noqa: E402
import plan_hand  # noqa: E402
import plan_input  # noqa: E402
import repo_checks  # noqa: E402
import review_input  # noqa: E402
from build_world import IMPLEMENTME  # noqa: E402
from repo_state import differences, new_files, repo_state  # noqa: E402
from shell import Stop  # noqa: E402

PLAN = """# App

## Chunks
### Chunk 1: A | status: ready
- [ ] T-1: Add x: a thing | done: it works (after: none)

- [ ] T-2: Add y | done: it works (after: T-1)

- [ ] T-3: Architecture page: draw it | done: it shows (rests on D-1) (after: none)
"""


@pytest.fixture
def app(tmp_path, monkeypatch):
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "gh").write_text('#!/bin/sh\ncase "$*" in "repo view"*) echo me/app;; *"--state open"*) cat "$OPEN";; *) echo "[]";; esac\n')
    (tmp_path / "bin" / "gh").chmod(0o755)
    (tmp_path / "open.json").write_text("[]")
    for k, v in {"PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "HOME": str(tmp_path), "OPEN": str(tmp_path / "open.json"), **{f"GIT_{a}_{b}": "t@t" for a in ("AUTHOR", "COMMITTER") for b in ("NAME", "EMAIL")}}.items():
        monkeypatch.setenv(k, v)
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "app.git")
    git(tmp_path, "clone", "-q", "app.git", "app")
    folder = tmp_path / "app"
    git(folder, "checkout", "-q", "-B", "main")
    (folder / "plan.md").write_text(PLAN)
    (folder / "a.py").write_text("a\n")
    (folder / "AGENTS.md").write_text("# App\n\n## Checks\n- `echo tests run` and `false`\n- in `web/`: `echo x > ../a.py`\n\n## Other\n- `rm x`\n")
    (folder / "web").mkdir()
    (folder / "web" / "x.ts").write_text("x\n")
    git(folder, "add", ".")
    git(folder, "commit", "-q", "-m", "start")
    git(folder, "push", "-q", "-u", "origin", "main")
    return folder


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def test_the_checks_come_from_the_list_and_a_tracked_file_gets_its_text_back(app):
    text = repo_checks.results(app, "echo 2 passed", dict(os.environ))
    assert "- `echo 2 passed`: pass. 2 passed" in text and "- `echo tests run`: pass" in text and "- `false`: FAILED, exit code 1" in text
    assert "in `web`: pass" in text or "in `web/`: pass" in text
    assert "rm x" not in text and (app / "a.py").read_text() == "a\n" and "put the old content back: a.py" in text


def test_a_check_that_did_not_run_to_its_end_is_not_a_pass(app, monkeypatch):
    monkeypatch.setattr(repo_checks, "TIMEOUT", 1)
    (app / "AGENTS.md").write_text("## Checks\n- `true`\n")
    codes = []
    assert "not run (TimeoutExpired)" in repo_checks.results(app, "sleep 5", dict(os.environ), codes)
    assert codes == [None, 0] and repo_checks.passed(codes) is None
    assert [repo_checks.passed(x) for x in ([0], [None, 1], [], [None])] == [True, False, None, None]


def test_a_check_keeps_a_change_that_was_there_before(app):
    (app / "plan.md").write_text("mine\n")
    repo_checks.results(app, "true", dict(os.environ))
    assert (app / "plan.md").read_text() == "mine\n"


def test_an_app_with_no_list_is_said(app):
    (app / "AGENTS.md").unlink()
    assert "not run. AGENTS.md has no list" in repo_checks.results(app, "true", dict(os.environ))


def test_the_reviewer_gets_the_facts_and_the_replies_only_when_given(app):
    base = git(app, "rev-parse", "HEAD")
    text = review_input.text(app, base, IMPLEMENTME, ["a.py"], notes=["a trap", {"text": "a hole", "security": True}])
    assert [x for x in text.splitlines() if x.startswith("## ")] == ["## Changed files", "## Critical", "## Checks", "## truth.py", "## Implementer notes"]
    assert "- a.py" in text and "- a trap\n- a hole" in text
    assert "- thread t1 (changed): Renamed." in review_input.text(app, base, IMPLEMENTME, [], replies=[{"id": "t1", "action": "changed", "reply": "Renamed."}])


def test_a_change_of_a_reviewer_is_found_and_a_cache_is_not(app):
    before = repo_state(app), new_files(app)
    (app / "__pycache__").mkdir()
    (app / "__pycache__" / "a.pyc").write_text("x")
    assert (repo_state(app), new_files(app)) == before
    (app / "left.txt").write_text("x")
    assert differences(before[1], new_files(app)) == ["left.txt"] and repo_state(app) == before[0]
    git(app, "branch", "other-item")
    assert repo_state(app) == before[0]  # another item builds at the same time
    git(app, "checkout", "-q", "-b", "moved")
    assert differences(before[0], repo_state(app)) == ["the branch"]


def test_the_planner_gets_the_project_files_and_the_facts(app, tmp_path):
    (tmp_path / "open.json").write_text(json.dumps([{"number": 5, "headRefName": "t-9-z", "title": "T-9: Z", "files": [{"path": "z.py"}]}]))
    text, added = plan_input.plan_input("planner-wave", app, "T-1", tmp_path / "R")
    assert added == [] and "<plan.md>" in text and "<AGENTS.md>" in text and "- #5 t-9-z: T-9: Z | files: z.py" in text and "- start" in text
    assert "# T-1: Add x\nchunk: 1 | test_cmd: `echo tests run`" in text and "earlier plan" not in text


def test_each_planner_text_comes_only_when_it_counts(app, tmp_path):
    needed = {"number": 5, "title": "T-1: Add x", "body": "## Summary\nIt adds x.\n## Proof\nno", "files": []}
    text, added = plan_input.plan_input("planner-wave", app, "T-3", tmp_path / "R", needed=needed, earlier="# T-3\nissue: #12\n", changed="- a.py")
    assert added == ["planner-again", "planner-open-pr", "planner-page-item", "planner-rests-on"]
    assert "issue: #12" in text and "#5 T-1: Add x\nIt adds x.\nfiles:" in text and "docs/architecture/build.sh" in text


def test_the_owner_gets_the_next_item_or_a_clear_stop(tmp_path):
    prs = [{"number": 5, "headRefName": "t-1-x"}]
    assert plan_hand.choose(PLAN, None, []) == "T-1" and plan_hand.choose(PLAN, "T-3", prs) == "T-3"
    for tid, open_prs, why in (("T-9", [], "not in plan.md"), ("T-1", prs, "PR #5 of T-1"), ("T-2", prs, "PR #5 of T-1"), (None, prs, "PR #5 of T-1")):
        with pytest.raises(Stop, match=why):
            plan_hand.choose(PLAN, tid, open_prs)


def test_irs_implementme_makes_the_branch_and_then_only_asks_the_open_questions(app):
    mode, text, _, prompt = plan_hand.prepare(app, ["T-1"])
    assert mode == "planner-hand" and prompt == "Plan T-1." and git(app, "branch", "--show-current").startswith("t-1-") and "notes file: " in text
    (app / "IMPLEMENTME.md").write_text(IMPLEMENTME.replace("- none", "- which colour?"))
    mode, text, _, prompt = plan_hand.prepare(app, [])
    assert mode == "planner-answer" and prompt == "Ask me the questions of T-1." and "<plan.md>" not in text


def test_irs_implementme_never_touches_changes_of_the_owner(app):
    (app / "a.py").write_text("mine\n")
    with pytest.raises(Stop, match="not committed"):
        plan_hand.prepare(app, ["T-1"])
    assert (app / "a.py").read_text() == "mine\n"


def rules_after_main_changed(app, own=None):
    """What an agent gets in a branch, after main got a newer AGENTS.md. own: what the branch wrote in the file."""
    git(app, "checkout", "-q", "-b", "work")
    if own:
        (app / "AGENTS.md").write_text(own)
        git(app, "commit", "-qam", "own rules")
    git(app, "checkout", "-q", "main")
    (app / "AGENTS.md").write_text("new rules of main\n")
    git(app, "commit", "-qam", "new rules")
    git(app, "push", "-q")
    git(app, "checkout", "-q", "work")
    return "\n".join(agent_input.project_rules(app))


def test_an_agent_gets_the_newest_rules_of_main(app):
    text = rules_after_main_changed(app)
    assert "new rules of main" in text and "echo tests run" not in text


def test_a_branch_that_changes_the_rules_keeps_its_own(app):
    text = rules_after_main_changed(app, own="rules of the branch\n")
    assert "rules of the branch" in text and "new rules of main" not in text


def test_a_change_of_the_rules_that_is_not_committed_counts_too(app):
    (app / "AGENTS.md").write_text("not committed\n")
    assert "not committed" in "\n".join(agent_input.project_rules(app))


def test_the_rules_come_from_the_file_behind_a_link(app):
    (app / "CLAUDE.md").write_text("rules behind the link\n")
    (app / "AGENTS.md").unlink()
    (app / "AGENTS.md").symlink_to("CLAUDE.md")
    git(app, "add", ".")
    git(app, "commit", "-qm", "link")
    git(app, "push", "-q")
    git(app, "checkout", "-q", "-b", "work")
    git(app, "checkout", "-q", "main")
    (app / "CLAUDE.md").write_text("newer rules behind the link\n")
    git(app, "commit", "-qam", "newer")
    git(app, "push", "-q")
    git(app, "checkout", "-q", "work")
    assert agent_input.project_rules(app) == ["<AGENTS.md>\nnewer rules behind the link\n</AGENTS.md>"]


def test_a_repo_with_no_main_on_a_server_uses_its_folder(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("only here\n")
    assert agent_input.project_rules(tmp_path) == ["<CLAUDE.md>\nonly here\n</CLAUDE.md>"]
