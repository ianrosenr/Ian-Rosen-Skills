"""Free tests for skills/shipit/automerge.py. Run: uv run --with pytest pytest tests/test_automerge.py"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import automerge
import wave


def patch(path, *lines):
    return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n" + "\n".join(lines)


@pytest.mark.parametrize("path, rule", [
    (".github/workflows/ci.yml", "deploy or CI"), (".github/shipit-critical.txt", "deploy or CI"), ("Dockerfile", "deploy or CI"), ("src/Dockerfile.dev", "deploy or CI"),
    ("deploy/values.yaml", "deploy or CI"), ("src/migrations/004.sql", "database migration"), ("migrations/1.sql", "database migration"),
    ("web/package.json", "library change"), ("uv.lock", "library change"), ("AGENTS.md", "agent permissions"), (".claude/settings.json", "agent permissions"),
    ("src/.claude/skills/x/SKILL.md", "agent permissions"), ("docs/adr/0001.md", "changed decision"), (".env", "secret or login"), ("src/app/x.py", "paid X API"),
])
def test_critical_paths(path, rule):
    assert rule in automerge.critical({path: 1}, "", "src/app/x.py  paid X API\n")


@pytest.mark.parametrize("text, rule", [
    ("+    db.execute('DELETE FROM items')", "data deletion"), ("+    path.unlink()", "data deletion"), ("+    headers = {'Authorization': t}", "secret or login"),
    ("-    r = get(url, follow_redirects=False)", "security setting"), ("+    subprocess.run(x)", "security setting"), ("+    run_apify(x)", "paid call"), ("-MAX_BYTES = 5", "changed limit"),
])
def test_critical_lines(text, rule):
    assert rule in automerge.critical({"src/a.py": 1}, patch("src/a.py", text), "")


def test_lines_that_look_like_a_header_are_read():
    assert "data deletion" in automerge.critical({"a.sql": 2}, patch("a.sql", "--- old", "+++ x", "+DROP TABLE a"), "")
    assert "data deletion" in automerge.critical({"a.py": 1}, patch("a.py", "+++ path.unlink()"), "")


def test_not_critical():
    assert automerge.critical({"src/a.py": 1, "src/README.md": 1, "deploy/README.md": 1}, patch("src/a.py", "+x = 1  ", "+MAX_A = 2", "+# a secret"), "") == {}
    assert automerge.critical({"tests/test_a.py": 1}, patch("tests/test_a.py", "+path.unlink()"), "") == {}
    assert "no critical list" in automerge.critical({"src/a.py": 1}, "", None)
    assert "binary file" in automerge.critical({"a.bin": None}, "", "")
    assert "file mode" in automerge.critical({"a": 1}, "diff --git a/a b/a\nnew file mode 120000\n@@ -0,0 +1 @@\n+x", "")


def test_ci_state():
    ok = {"conclusion": "SUCCESS"}
    assert automerge.ci_state([ok, {"conclusion": "SKIPPED"}, {"state": "SUCCESS"}]) == "pass"
    assert automerge.ci_state([ok, {"conclusion": "FAILURE"}]) == "failed"
    for unknown in ([], None, [{"conclusion": "SKIPPED"}], [ok, {"conclusion": "", "status": "QUEUED"}], [ok, {"conclusion": "NEW_WORD"}]):
        assert automerge.ci_state(unknown) == "pending"


@pytest.fixture
def repo(tmp_path):
    def git(*a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path, check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q", "-b", "main")
    (tmp_path / "a.py").write_text("".join(f"line{i}\n" for i in range(30)))
    (tmp_path / "plan.md").write_text("plan\n")
    git("add", ".")
    git("commit", "-qm", "start")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    git("checkout", "-qb", "t-1-x")
    (tmp_path / "a.py").write_text((tmp_path / "a.py").read_text().replace("line20", "new20"))
    git("commit", "-qam", "work")
    return tmp_path, git


def test_the_patch_is_the_same_after_the_plan_check_and_after_an_update_with_main(repo):
    path, git = repo
    read = git("rev-parse", "HEAD")
    first = automerge.patch_id(path, read)
    (path / "plan.md").write_text("plan x\n")
    git("commit", "-qam", "done")
    git("checkout", "-q", "main")
    (path / "a.py").write_text("top\n" + (path / "a.py").read_text().replace("line19", "main19"))  # the line next to the change of the PR moved and is not the same
    git("commit", "-qam", "other")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    git("checkout", "-q", "t-1-x")
    merge = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "merge", "-q", "--no-edit", "main"], cwd=path, capture_output=True)
    if merge.returncode:  # lines next to each other: solve it by hand, keep both
        text = git("show", "main:a.py").replace("line20", "new20")
        (path / "a.py").write_text(text + "\n")
        git("commit", "-qam", "merge")
    assert first and automerge.patch_id(path, "HEAD") == first
    assert automerge.patch_id(path, read) == first  # the reviewed commit gives the same number also now


@pytest.mark.parametrize("old, new", [("line5", "other5"), ("new20", "new 20")])
def test_a_change_after_the_review_gives_another_patch(repo, old, new):
    path, git = repo
    first = automerge.patch_id(path, "HEAD")
    (path / "a.py").write_text((path / "a.py").read_text().replace(old, new, 1))
    git("commit", "-qam", "by hand")
    assert automerge.patch_id(path, "HEAD") != first


PLAN = "### Chunk 1: X | status: ready\n- [ ] T-1: a (after: none)\n- [ ] T-2: b (after: none)\n"


def test_plan_checks_and_check_items():
    one = PLAN.replace("[ ] T-1", "[x] T-1")
    both = one.replace("[ ] T-2", "[x] T-2").replace("ready", "done")
    assert wave.plan_checks(PLAN, one) == {"T-1"}
    assert wave.check_items(PLAN, {"T-1"}) == one and wave.check_items(one, {"T-2"}) == both
    assert wave.plan_checks(one, both) == {"T-2"}
    assert wave.plan_checks(PLAN, one.replace("b (after", "other (after")) is None
    assert wave.plan_checks(PLAN, one + "- [ ] T-3: new\n") is None
    assert wave.plan_checks(one, PLAN) is None  # it takes a check away
