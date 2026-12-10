"""Free unit tests for skills/shipit/checks.py. Run: uv run --with pytest pytest tests/test_checks.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
from checks import has_ci, line, summarize  # noqa: E402


def c(name, bucket):
    return {"name": name, "bucket": bucket, "link": f"https://ci/{name}"}


def test_no_checks_yet_is_pending():
    assert summarize([]) == ("pending", [])


def test_one_pending_check_is_pending():
    assert summarize([c("lint", "pass"), c("test", "pending")])[0] == "pending"


def test_pass_and_skipping_is_pass():
    assert summarize([c("test", "pass"), c("release", "skipping")]) == ("pass", [])


def test_a_failed_check_is_named_with_its_link():
    state, failed = summarize([c("test", "fail"), c("build", "skipping"), c("lint", "pass")])
    assert line(state, failed, 570) == "checks: failed: test https://ci/test"


def test_no_workflows_folder_is_no_ci(tmp_path):
    assert not has_ci(tmp_path)


def test_empty_workflows_folder_is_no_ci(tmp_path):
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    assert not has_ci(tmp_path)


def test_a_workflow_file_is_ci(tmp_path):
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "workflows" / "test.yml").write_text("on: pull_request\n")
    assert has_ci(tmp_path)


def test_no_ci_returns_at_once_with_its_line(tmp_path):
    from checks import wait_checks
    state, failed = wait_checks(1, cwd=tmp_path, timeout=570)
    assert line(state, failed, 570) == "checks: none (repo has no CI)"
