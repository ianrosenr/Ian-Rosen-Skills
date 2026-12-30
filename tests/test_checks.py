"""Free unit tests for skills/shipit/checks.py. Run: uv run --with pytest pytest tests/test_checks.py"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
from checks import has_ci, line, summarize, wait_checks  # noqa: E402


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


def workflow(tmp_path, text, name="w.yml"):
    d = tmp_path / ".github" / "workflows"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(text)
    return tmp_path


def test_only_reusable_workflows_is_no_ci(tmp_path):
    # the word "push" is in a step, not in the `on:` key
    text = "name: deploy\non:\n  workflow_call:\n    inputs:\n      dir:\n        type: string\njobs:\n  build:\n    steps:\n      - run: docker push image\n"
    assert not has_ci(workflow(tmp_path, text))


def test_schedule_and_manual_start_is_no_ci(tmp_path):
    assert not has_ci(workflow(tmp_path, "on:\n  schedule:\n    - cron: '0 5 * * *'\n  workflow_dispatch:\njobs: {}\n"))


def test_one_pr_workflow_next_to_a_reusable_one_is_ci(tmp_path):
    workflow(tmp_path, "on:\n  workflow_call:\njobs: {}\n", "deploy.yml")
    assert has_ci(workflow(tmp_path, "on:\n  pull_request:\n    branches: [main]\njobs: {}\n", "test.yml"))


def test_each_form_of_the_on_key_is_ci(tmp_path):
    for i, text in enumerate(["on: push\n", "on: [push, pull_request]\n", '"on":\n  pull_request_target:\n', "on:\n  # checks\n\n  push:\n    branches: [main]\njobs: {}\n"]):
        assert has_ci(workflow(tmp_path / str(i), text)), text


def test_a_workflow_with_no_on_key_counts_as_ci(tmp_path):
    assert has_ci(workflow(tmp_path, "jobs: {}\n"))


def test_no_ci_returns_at_once_with_its_line(tmp_path):
    state, failed = wait_checks(1, cwd=tmp_path, timeout=570)
    assert line(state, failed, 570) == "checks: none (repo has no CI)"


def fake_gh(tmp_path, monkeypatch, looks):
    """A `gh` with one (checks, mergeable) for each look. The last one repeats. Return the list of the sleeps."""
    import checks
    workflow(tmp_path, "on: pull_request\n")
    seen, sleeps, real = [], [], subprocess.run

    def gh(command, **k):
        if command[0] != "gh":
            return real(command, **k)
        if command[:3] == ["gh", "pr", "checks"]:
            seen.append(1)
        now = looks[min(len(seen), len(looks)) - 1]
        out = json.dumps(now[0]) if command[:3] == ["gh", "pr", "checks"] else json.dumps({"mergeable": now[1]}) if now[1] else ""
        return subprocess.CompletedProcess(command, 0, out, "")

    monkeypatch.setattr(checks.subprocess, "run", gh)
    monkeypatch.setattr(checks.time, "sleep", sleeps.append)
    monkeypatch.setattr(checks.time, "monotonic", lambda: sum(sleeps))
    return sleeps


def test_a_pr_with_a_conflict_ends_the_wait_because_github_starts_no_checks(tmp_path, monkeypatch):
    sleeps = fake_gh(tmp_path, monkeypatch, [([], "UNKNOWN"), ([], "CONFLICTING")])
    state, failed = wait_checks(7, cwd=tmp_path, timeout=1200)
    assert (state, failed) == ("conflict", []) and sum(sleeps) <= 60
    assert line(state, failed, 1200) == "checks: not started: the PR has a conflict with main"


def test_one_old_conflict_answer_after_a_push_does_not_end_the_wait(tmp_path, monkeypatch):
    fake_gh(tmp_path, monkeypatch, [([], "CONFLICTING"), ([], "MERGEABLE"), ([], "CONFLICTING"), ([c("test", "pass")], "MERGEABLE")])
    assert wait_checks(7, cwd=tmp_path, timeout=1200) == ("pass", [])


def test_checks_that_run_count_also_when_the_pr_has_a_conflict(tmp_path, monkeypatch):
    fake_gh(tmp_path, monkeypatch, [([c("test", "pending")], "CONFLICTING")] * 3 + [([c("test", "fail")], "CONFLICTING")])
    assert wait_checks(7, cwd=tmp_path, timeout=1200)[0] == "failed"


def test_no_checks_and_no_answer_about_a_conflict_waits_until_the_limit(tmp_path, monkeypatch):
    sleeps = fake_gh(tmp_path, monkeypatch, [([], None)])
    assert wait_checks(7, cwd=tmp_path, timeout=60)[0] == "pending" and sum(sleeps) > 60
