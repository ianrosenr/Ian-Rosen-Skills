"""Free tests for skills/shipit/testing/: the record of each check that shipit runs. Real git repos and real commands in a temporary folder.
Run: uv run --with pytest pytest tests/test_testing_record.py"""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import repo_checks  # noqa: E402
from testing import key, record, report, store  # noqa: E402


def git(top, *args):
    return subprocess.run(["git", *args], cwd=top, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def app(tmp_path, monkeypatch):
    """A repo that measures, with one file, one ignored .env and its own record."""
    monkeypatch.setenv("IRS_TEST_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("IRS_TEST_RUN", raising=False)
    top = tmp_path / "app"
    top.mkdir()
    git(top, "init", "-q", "-b", "main")
    git(top, "config", "user.name", "t")
    git(top, "config", "user.email", "t@example.com")
    (top / ".gitignore").write_text(".env*\n")
    (top / "a.py").write_text("x = 1\n")
    git(top, "add", "-A")
    git(top, "commit", "-q", "-m", "one")
    (top / ".env").write_text("TOKEN=made-up\n")
    (top / ".git" / "irs-test-mode").write_text("measure\n")
    return top


def rows():
    return store.runs()


def test_a_check_before_a_review_is_recorded_with_its_numbers(app):
    text = repo_checks.results(app, "echo '3 passed, 1 skipped in 0.1s'; sleep 0.2", dict(os.environ))
    assert "pass. 3 passed, 1 skipped" in text
    [r] = rows()
    assert (r["exit"], r["passed"], r["skipped"], r["failed"], r["folder"], r["branch"]) == (0, 3, 1, 0, ".", "main")
    assert 0.2 <= r["seconds"] < 5 and r["cpu"] >= 0 and r["memory_mb"] > 0 and r["key"] and not r["changed"] and r["caller"] == "check before a review"


def test_a_failed_check_and_a_check_over_its_limit_are_recorded(app, monkeypatch):
    codes = []
    assert "FAILED, exit code 3" in repo_checks.results(app, "echo '2 failed, 1 passed'; exit 3", dict(os.environ), codes)
    monkeypatch.setattr(repo_checks, "TIMEOUT", 0.3)
    assert "not run (TimeoutExpired)" in repo_checks.results(app, "sleep 20", dict(os.environ), codes)
    assert codes == [3, None] and [(r["exit"], r["failed"]) for r in rows()] == [(3, 2), (None, 0)]


def test_nothing_is_recorded_when_the_repo_does_not_measure(app):
    (app / ".git" / "irs-test-mode").unlink()
    repo_checks.results(app, "true", dict(os.environ))
    (app / ".git" / "irs-test-mode").write_text("off")
    repo_checks.results(app, "true", dict(os.environ))
    assert not store.file().exists()


def test_a_check_inside_a_recorded_run_is_not_counted_again(app):
    record.run("true", app, {**os.environ, "IRS_TEST_RUN": "outer"}, 10, "x")
    assert not store.file().exists()
    r = record.run("echo $IRS_TEST_RUN", app, dict(os.environ), 10, "x")
    assert r.stdout.decode().strip() == rows()[0]["id"]


def test_a_broken_record_never_changes_the_result_of_a_check(app, tmp_path):
    (tmp_path / "state").write_text("a file, not a folder")
    codes = []
    assert "FAILED, exit code 4" in repo_checks.results(app, "exit 4", dict(os.environ), codes) and codes == [4]


def test_a_stop_of_shipit_also_stops_the_check(app, monkeypatch):
    def stop(pid, _):
        raise KeyboardInterrupt
    monkeypatch.setattr(record.os, "wait4", stop)
    with pytest.raises(KeyboardInterrupt):
        record.run("sleep 2; touch late", app, dict(os.environ), 10, "x")
    time.sleep(2.5)
    assert not (app / "late").exists()


def test_a_newer_format_of_the_record_is_left_alone(app):
    with store.open_db() as db:
        db.execute(f"PRAGMA user_version = {store.FORMAT + 1}")
    repo_checks.results(app, "true", dict(os.environ))
    with pytest.raises(store.Newer):
        rows()


def test_a_check_that_changes_a_file_is_marked(app):
    repo_checks.results(app, "echo 'x = 2' > a.py", dict(os.environ))
    assert rows()[0]["changed"] == 1 and (app / "a.py").read_text() == "x = 1\n"


def of(top, command="pytest", env=None):
    return key.of(top, ".", command, env or {"A": "1", "PATH": os.environ["PATH"]})


@pytest.mark.parametrize("change", [
    lambda t: (t / "a.py").write_text("x = 2\n"),
    lambda t: (t / "new.py").write_text("y\n"),
    lambda t: (t / "a.py").unlink(),
    lambda t: (t / ".env").write_text("TOKEN=other\n"),
    lambda t: (t / ".env.local").write_text("A=1\n"),
    lambda t: (t / "a.py").chmod(0o755),
])
def test_each_change_of_the_content_gives_a_new_key(app, change):
    before = of(app)
    change(app)
    assert of(app) != before


def test_the_key_needs_the_same_command_and_variables_but_not_the_same_session(app):
    base = {"A": "1", "PATH": os.environ["PATH"]}
    assert of(app, "pytest -x") != of(app) and of(app, env={**base, "A": "2"}) != of(app)
    assert of(app, env={**base, "TMPDIR": "/x", "CLAUDE_CODE_SESSION_ID": "1", "CODEX_THREAD_ID": "2"}) == of(app)
    assert all(of(app, env={**base, name: "x"}) != of(app) for name in ("IRS_PROVIDER", "IRS_ROLE", "CODEX_HOME", "CLAUDE_CONFIG_DIR"))


def test_a_commit_or_a_second_worktree_with_the_same_content_keeps_the_key(app, tmp_path):
    (app / "new.py").write_text("y\n")
    before, status = of(app), git(app, "status", "--porcelain")
    assert git(app, "status", "--porcelain") == status == "?? new.py"  # the index of the repo did not change
    git(app, "add", "-A")
    git(app, "commit", "-q", "-m", "two")
    assert of(app) == before
    git(app, "worktree", "add", "-q", str(tmp_path / "second"))
    (tmp_path / "second" / ".env").write_text("TOKEN=made-up\n")
    assert of(tmp_path / "second") == before


def test_the_key_leaves_no_object_in_the_repo(app):
    count = git(app, "count-objects")
    (app / "new.py").write_text("y" * 1000)
    of(app)
    assert git(app, "count-objects") == count


def test_the_record_adds_less_than_one_second(app):
    start = time.monotonic()
    record.run("true", app, dict(os.environ), 10, "x")
    assert time.monotonic() - start < 1


def test_the_report_shows_runs_that_repeat_a_pass_with_the_same_key(app):
    for _ in range(3):
        record.run("echo 1 passed", app, dict(os.environ), 10, "x")
    record.run("exit 1", app, dict(os.environ), 10, "x")
    record.run("exit 1", app, dict(os.environ), 10, "x")
    text = report.text(rows())
    assert "| app | 5 |" in text and "| 2 |" in text  # two runs repeat a pass. A failure is not a repeat


@pytest.mark.parametrize(("output", "counts"), [
    ("== 2 failed, 451 passed, 3 skipped, 1 error in 9.1s ==", (451, 3, 3)),
    ("453 passed in 183.05s (0:03:03)", (453, 0, 0)),
    (" Test Files  1 failed | 4 passed (5)\n      Tests  2 failed | 30 passed | 1 skipped (33)\n   Duration  2s", (30, 2, 1)),
    ("\x1b[32m7 passed\x1b[0m in 1s", (7, 0, 0)),
    ("All checks passed!", (0, 0, 0)),
])
def test_the_counts_of_pytest_and_vitest(output, counts):
    assert record.counts(output) == counts
