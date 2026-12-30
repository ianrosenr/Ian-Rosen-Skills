"""Free tests for skills/shipit/repo_tests.py: the test command and the CI test job that a repo names in AGENTS.md.
Run: uv run --with pytest pytest tests/test_repo_tests.py"""
import json
import subprocess
import sys

import pytest

from build_world import SHIPIT, World

sys.path.insert(0, str(SHIPIT))
import checks  # noqa: E402
import drafts  # noqa: E402
import plan_input  # noqa: E402
import repo_checks  # noqa: E402
import repo_tests  # noqa: E402

AGENTS = "# App\n\n## Checks\n- `uv run tests/check_words.py`\n- `uv run pytest tests/fast`\n- Test command: `uv run pytest tests/fast`\n- CI test job: `tests`\n\n## Layout\n- CI test job: `other`\n"


def git(top, *args):
    return subprocess.run(["git", *args], cwd=top, check=True, capture_output=True, text=True).stdout.strip()


def on_main(w, files, link=None):
    """Put files on main of GitHub. link: AGENTS.md is a link to this file."""
    git(w.app, "checkout", "-q", "main")
    for name, text in files.items():
        (w.app / name).parent.mkdir(parents=True, exist_ok=True)
        (w.app / name).write_text(text)
    if link:
        (w.app / "AGENTS.md").unlink(missing_ok=True)
        (w.app / "AGENTS.md").symlink_to(link)
    git(w.app, "add", "-A")
    git(w.app, "commit", "-q", "-m", "rules")
    git(w.app, "push", "-q", "origin", "main")
    git(w.app, "fetch", "-q", "origin")


def row(name, conclusion="SUCCESS"):
    return {"name": name, "workflowName": "w", "status": "COMPLETED", "conclusion": conclusion, "startedAt": "2026-01-01T00:00:00Z", "completedAt": "2026-01-01T00:01:00Z"}


def test_the_two_lines_are_read_only_from_the_list_checks_and_add_no_check():
    assert repo_tests.named(AGENTS, "Test command") == "uv run pytest tests/fast"
    assert repo_tests.named(AGENTS, "CI test job") == "tests"
    assert repo_tests.named("# App\n- CI test job: `x`\n", "CI test job") == ""
    assert repo_checks.commands(AGENTS, "uv run pytest tests/fast") == [(".", "uv run pytest tests/fast"), (".", "uv run tests/check_words.py")]


def test_a_plan_item_gets_the_named_test_command(tmp_path):
    first = lambda: plan_input.head("T-1", {"n": 1}, "- [ ] T-1: Add x", tmp_path, "1", "none", "").splitlines()[1]  # noqa: E731
    (tmp_path / "AGENTS.md").write_text(AGENTS)
    assert "test_cmd: `uv run pytest tests/fast`" in first()
    (tmp_path / "AGENTS.md").write_text(AGENTS.replace("- Test command: `uv run pytest tests/fast`\n", ""))
    assert "test_cmd: `uv run tests/check_words.py`" in first()  # no name: the first check with the word test, as before


@pytest.mark.parametrize(("rows", "ready"), [
    ([row("words")], False),
    ([row("words"), row("tests")], True),
    ([row("tests (1)"), row("tests (2)")], True),
    ([row("tests (1)"), row("tests (2)", "SKIPPED")], False),
    ([row("tests", "SKIPPED")], False),
    ([row("tests-of-docs")], False),
    ([row("tests"), row("words", "FAILURE")], False),
    ([], False),
])
@pytest.mark.parametrize("link", [None, "CLAUDE.md"])
def test_a_draft_gets_ready_only_when_the_named_job_is_green(tmp_path, rows, ready, link):
    w = World(tmp_path, {})
    on_main(w, {link or "AGENTS.md": AGENTS}, link)
    assert drafts.passed(w.app, {"headRefOid": git(w.app, "rev-parse", "HEAD"), "statusCheckRollup": rows}) is ready


def test_a_branch_cannot_remove_the_name_of_the_job(tmp_path):
    w = World(tmp_path, {})
    on_main(w, {"AGENTS.md": AGENTS})
    git(w.app, "checkout", "-q", "-b", "sly")
    (w.app / "AGENTS.md").write_text("# App\n")
    git(w.app, "commit", "-q", "-am", "no job")
    assert repo_tests.ci_job(w.app) == "tests"


def test_a_repo_that_names_no_job_works_as_before(tmp_path):
    w = World(tmp_path, {})
    on_main(w, {"AGENTS.md": AGENTS.replace("`tests`", "none")})
    assert repo_tests.ci_job(w.app) == "" and drafts.passed(w.app, {"headRefOid": "x", "statusCheckRollup": [row("words")]})


@pytest.mark.parametrize(("later", "state"), [("pass", "pass"), ("skipping", "failed"), ("fail", "failed")])
def test_the_wait_goes_on_until_the_named_job_ends(tmp_path, monkeypatch, later, state):
    """GitHub shows a fast check first. The test job comes some seconds later."""
    w = World(tmp_path, {})
    on_main(w, {"AGENTS.md": AGENTS, ".github/workflows/ci.yml": "on: pull_request\n"})
    c = lambda name, bucket: {"name": name, "bucket": bucket, "link": "L"}  # noqa: E731
    looks, real = [[c("words", "pass")], [c("words", "pass"), c("tests", later)]], subprocess.run

    def run(command, **k):
        if command[0] != "gh":
            return real(command, **k)
        return subprocess.CompletedProcess(command, 0, json.dumps(looks.pop(0) if command[2] == "checks" else {"mergeable": "MERGEABLE"}), "")

    monkeypatch.setattr(checks.subprocess, "run", run)
    monkeypatch.setattr(checks, "INTERVAL", 0)
    assert checks.wait_checks(7, w.app, 60)[0] == state and not looks
