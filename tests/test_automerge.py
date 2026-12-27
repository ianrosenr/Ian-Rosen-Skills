"""Free tests for skills/shipit/automerge.py. Run: uv run --with pytest pytest tests/test_automerge.py"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import automerge
import plan_md


def patch(path, *lines):
    return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n" + "\n".join(lines)


@pytest.mark.parametrize("path, rule", [
    (".github/workflows/ci.yml", "deploy or CI"), (".github/shipit-critical.txt", "deploy or CI"), ("Dockerfile", "deploy or CI"), ("src/Dockerfile.dev", "deploy or CI"),
    ("deploy/values.yaml", "deploy or CI"), ("src/migrations/004.sql", "database migration"), ("migrations/1.sql", "database migration"),
    ("web/package.json", "library change"), ("uv.lock", "library change"), ("AGENTS.md", "agent permissions"), (".claude/settings.json", "agent permissions"),
    ("src/.claude/skills/x/SKILL.md", "agent permissions"), ("docs/adr/0001.md", "changed decision"), (".env", "secret or login"), ("src/app/x.py", "paid X API"),
    ("Makefile", "deploy or CI"), ("scripts/release.sh", "deploy or CI"), ("yarn.lock", "library change"), ("skills/a/SKILL.md", "agent permissions"), ("agents/a.md", "agent permissions"),
    ("docs/decisions.md", "changed decision"), ("docs/hosting.md", "deploy or CI"), ("docs/outside-systems.md", "agent permissions"),
])
def test_critical_paths(path, rule):
    assert rule in automerge.critical({path: 1}, "", "src/app/x.py  paid X API\n")


@pytest.mark.parametrize("text, rule", [
    ("+    db.execute('DELETE FROM items')", "data deletion"), ("+    path.unlink()", "data deletion"), ("+    headers = {'Authorization': t}", "secret or login"),
    ("-    r = get(url, follow_redirects=False)", "security setting"), ("+    subprocess.run(x)", "security setting"), ("+    run_apify(x)", "paid call"), ("-MAX_BYTES = 5", "changed limit"),
    ("+fs.unlinkSync(x)", "data deletion"), ("+ALTER TABLE t DROP c", "data deletion"), ("+pickle.loads(x)", "security setting"),
])
def test_critical_lines(text, rule):
    assert rule in automerge.critical({"src/a.py": 1}, patch("src/a.py", text), "")


def test_lines_that_look_like_a_header_are_read():
    assert "data deletion" in automerge.critical({"a.sql": 2}, patch("a.sql", "--- old", "+++ x", "+DROP TABLE a"), "")
    assert "data deletion" in automerge.critical({"a.py": 1}, patch("a.py", "+++ path.unlink()"), "")


def test_not_critical():
    assert automerge.critical({"src/a.py": 1, "src/README.md": 1, "deploy/README.md": 1}, patch("src/a.py", "+x = 1  ", "+MAX_A = 2", "+# a secret"), "") == {}
    assert automerge.critical({"tests/test_a.py": 1}, patch("tests/test_a.py", "+path.unlink()"), "") == {}
    assert "data deletion" in automerge.critical({"src/test_utils.py": 1}, patch("src/test_utils.py", "+rmtree(home)"), "")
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


def test_the_code_is_the_same_after_the_plan_check_and_after_an_update_with_main(repo):
    path, git = repo
    read = git("rev-parse", "HEAD")
    (path / "plan.md").write_text("plan x\n")
    git("commit", "-qam", "done")
    git("checkout", "-q", "main")
    (path / "a.py").write_text("top\n" + (path / "a.py").read_text())  # the change of the PR moves down one line
    git("commit", "-qam", "other")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    git("checkout", "-q", "t-1-x")
    git("merge", "-q", "--no-edit", "main")
    assert automerge.same_code(path, read, "HEAD")


@pytest.mark.parametrize("old, new", [("line5", "other5"), ("new20", "new 20")])
def test_a_change_after_the_review_is_seen(repo, old, new):
    path, git = repo
    read = git("rev-parse", "HEAD")
    (path / "a.py").write_text((path / "a.py").read_text().replace(old, new, 1))
    git("commit", "-qam", "by hand")
    assert not automerge.same_code(path, read, "HEAD")


def test_a_line_that_moved_after_the_review_is_seen(repo):
    path, git = repo
    read = git("rev-parse", "HEAD")
    lines = (path / "a.py").read_text().splitlines(keepends=True)
    lines[20], lines[10] = "line20\n", "new20\n"
    (path / "a.py").write_text("".join(lines))
    git("commit", "-qam", "move")
    assert not automerge.same_code(path, read, "HEAD")


def test_a_conflict_in_code_after_the_review_is_seen_and_one_in_the_plan_is_not(repo):
    path, git = repo
    (path / "plan.md").write_text("plan pr\n")
    git("commit", "-qam", "done")
    read = git("rev-parse", "HEAD")
    for name, text, same in (("plan.md", "plan main\n", True), ("a.py", "all new\n", False)):
        git("checkout", "-q", "main")
        (path / name).write_text(text)
        git("commit", "-qam", "other")
        git("update-ref", "refs/remotes/origin/main", "HEAD")
        git("checkout", "-q", "t-1-x")
        git("merge", "-q", "--no-edit", "-X", "ours", "main")
        assert automerge.same_code(path, read, "HEAD") is same


def test_code_after_a_lone_carriage_return_is_read(repo):
    path, git = repo
    for text in (b"x = 2\rimport os; os.remove('a')\n", b"# note\rimport os; os.remove('a')\n", b"x = 1\n\x0c\nimport os; os.remove('a')\n"):
        (path / "b.py").write_bytes(text)
        git("add", ".")
        git("commit", "-qm", "cr")
        assert "data deletion" in automerge.critical(*automerge.changes(path, "origin/main", "HEAD"), "")


def test_a_changed_link_is_critical(repo):
    path, git = repo
    (path / "link").symlink_to("a.py")
    git("add", ".")
    git("commit", "-qm", "link")
    before = git("rev-parse", "HEAD")
    (path / "link").unlink()
    (path / "link").symlink_to("/etc/passwd")
    git("commit", "-qam", "target")
    assert "file mode" in automerge.critical(*automerge.changes(path, before, "HEAD"), "")


def test_a_proof_with_a_wrong_form_is_no_proof():
    review = {"verdict": "clean", "owner_review": {"needed": "no", "reason": "x"}, "proof": ["it works"]}
    assert automerge.review_reasons(review, "clean after round 1", True) == ["not fully proven: the proof has a wrong form"]


PLAN = "### Chunk 1: X | status: ready\n- [ ] T-1: a (after: none)\n- [ ] T-2: b (after: none)\n"


def test_plan_checks_and_check_items():
    one = PLAN.replace("[ ] T-1", "[x] T-1")
    both = one.replace("[ ] T-2", "[x] T-2").replace("ready", "done")
    assert plan_md.plan_checks(PLAN, one) == {"T-1"}
    assert plan_md.check_items(PLAN, {"T-1"}) == one and plan_md.check_items(one, {"T-2"}) == both
    assert plan_md.plan_checks(one, both) == {"T-2"}
    assert plan_md.plan_checks(PLAN, one.replace("b (after", "other (after")) is None
    assert plan_md.plan_checks(PLAN, one + "- [ ] T-3: new\n") is None
    other = "### Chunk 2: Y | status: ready\n- [ ] T-9: z (after: none)\n"
    assert plan_md.plan_checks(PLAN + other, one + other.replace("ready", "done")) is None  # it closes a chunk that is not complete
    assert plan_md.plan_checks(PLAN, PLAN.replace("ready", "done")) is None
    assert plan_md.plan_checks(one, PLAN) is None  # it takes a check away
    marked = plan_md.check_items(PLAN, {"T-1"}, prs={"T-1": "homelab#12"})
    assert "- [x] T-1: a (after: none) (pr: homelab#12)\n" in marked and plan_md.plan_checks(PLAN, marked) == {"T-1"}
    assert plan_md.plan_checks(PLAN, marked.replace("[x] T-1: a", "[x] T-1: other")) is None
    assert plan_md.plan_checks(PLAN, marked.replace("homelab#12)", "homelab#12) and more")) is None


@pytest.mark.parametrize("pr_deletes", [True, False])
def test_a_file_that_one_side_deleted_is_a_conflict_that_nobody_reviewed(repo, pr_deletes):
    path, git = repo
    def change(delete):
        (path / "a.py").unlink() if delete else (path / "a.py").write_text("changed\n")
        git("commit", "-qam", "x")
    change(pr_deletes)
    read = git("rev-parse", "HEAD")
    git("checkout", "-q", "main")
    change(not pr_deletes)
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    git("checkout", "-q", "t-1-x")
    subprocess.run(["git", "merge", "-q", "main"], cwd=path, capture_output=True)
    (path / "a.py").write_text("changed\n")  # a person keeps the file
    git("add", "a.py")
    git("commit", "-qm", "solved")
    assert not automerge.same_code(path, read, "HEAD")


def test_a_folder_with_the_name_of_a_plan_file_is_compared(repo):
    path, git = repo
    read = git("rev-parse", "HEAD")
    (path / "IMPLEMENTME.md").mkdir()
    (path / "IMPLEMENTME.md" / "new.py").write_text("x = 1\n")
    git("add", ".")
    git("commit", "-qm", "folder")
    assert not automerge.same_code(path, read, "HEAD")


def test_a_changed_submodule_is_seen_with_each_git_setting(repo):
    path, git = repo
    git("config", "diff.ignoreSubmodules", "all")
    git("update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},sub")
    git("commit", "-qm", "sub")
    read = git("rev-parse", "HEAD")
    git("update-index", "--cacheinfo", f"160000,{'2' * 40},sub")
    git("commit", "-qm", "sub changed")
    assert not automerge.same_code(path, read, "HEAD")
    assert "file mode" in automerge.critical(*automerge.changes(path, read, "HEAD"), "")


def test_a_docs_entry_is_not_a_proof_of_code():
    review = {"verdict": "clean", "owner_review": {"needed": "no", "reason": "x"}, "proof": [{"item": "Done when 2", "kind": "docs"}]}
    assert automerge.review_reasons(review, "clean after round 1", True) == ["no proof"]
    review["proof"].append({"item": "Done when 1", "kind": "test", "output": "1 passed", "fails_without": "1 failed"})
    assert automerge.review_reasons(review, "clean after round 1", True) == []


def test_a_result_with_no_full_proof_says_why_and_gives_the_command_of_the_owner():
    proof = [{"item": "Done when 1", "kind": "run", "output": "x", "fails_without": "y"}, {"item": "Done when 2", "kind": "test", "output": "x", "command": "pytest"},
             {"item": "Done when 3", "kind": "none", "why": "no token", "command": "T=1 pytest"}, {"item": "Done when 4", "kind": "docs"}, "bad"]
    assert automerge.proof_gaps({"proof": proof}) == [["Done when 2", "it ran, but no test was shown to fail without the change", ""], ["Done when 3", "no token", "T=1 pytest"]]
