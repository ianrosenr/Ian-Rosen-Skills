"""Free tests for the git operations of skills/shipit/wave.py: can a wave lose or damage work? Each test uses real git.
Run: uv run --with pytest pytest tests/test_wave_git.py

A test marked LOSS or DEFECT fails on shipit 1.38.0: it shows a defect. A test marked SAFE passes: it keeps a safe behavior.
HOME is a temporary folder in each wave, so the real add-report.sh never runs.
"""
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import worktrees  # noqa: E402
from test_wave import NO_QUESTIONS, ONE, QUESTION, git, sandbox, wave  # noqa: E402


def commit(repo, name, text, message="change", push=False):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", message)
    if push:
        git(repo, "push", "-q")
    return git(repo, "rev-parse", "HEAD").strip()


def branches(repo):
    return git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").split()


# --- LOSS: the start of a wave deletes each local branch whose remote branch is gone (wave.py look(), `[gone]`) ---

def test_loss_a_branch_of_the_owner_with_commits_that_are_not_pushed_stays(tmp_path):
    app = sandbox(tmp_path, ONE)
    git(app, "checkout", "-q", "-b", "feature")
    commit(app, "f.py", "1\n")
    git(app, "push", "-q", "-u", "origin", "feature")
    git(app, "push", "-q", "origin", "--delete", "feature")  # GitHub deletes the branch when its PR merges
    work = commit(app, "f.py", "2\n", "more work, not pushed")
    git(app, "checkout", "-q", "main")
    wave(tmp_path, implementme=QUESTION)
    assert "feature" in branches(app), "the wave deleted a branch with a commit that is only on this Mac"
    assert git(app, "rev-parse", "feature").strip() == work


def test_loss_a_branch_whose_pr_was_closed_without_a_merge_stays(tmp_path):
    app = sandbox(tmp_path, ONE)
    git(app, "checkout", "-q", "-b", "experiment")
    commit(app, "e.py", "1\n")
    git(app, "push", "-q", "-u", "origin", "experiment")
    git(app, "checkout", "-q", "main")
    git(app, "push", "-q", "origin", "--delete", "experiment")  # closed, not merged: the local branch is the only copy
    wave(tmp_path, implementme=QUESTION)
    assert "experiment" in branches(app), "the wave deleted the only copy of commits that are not on main"


# --- LOSS: each look deletes the local branch plan-chunk-N when main shows chunk N as ready (wave.py look()) ---

def test_loss_a_plan_branch_with_a_commit_that_is_not_pushed_stays(tmp_path):
    app = sandbox(tmp_path, ONE)
    git(app, "checkout", "-q", "-b", "plan-chunk-1")  # the owner changes the plan of chunk 1 again, after its plan PR merged
    work = commit(app, "plan.md", ONE + "\n- [ ] T-2: Two (after: T-1)\n", "Plan: chunk 1, one more item")
    git(app, "checkout", "-q", "main")
    wave(tmp_path, implementme=QUESTION)
    assert "plan-chunk-1" in branches(app), "the wave deleted a plan branch with a commit that is only on this Mac"
    assert git(app, "rev-parse", "plan-chunk-1").strip() == work


# --- LOSS: a plan that is stale gets a new start, and `git worktree remove --force` deletes the changes of the build ---

def test_loss_changes_of_a_build_that_are_not_committed_stay_when_main_changes_a_file_of_the_plan(tmp_path):
    app = sandbox(tmp_path, ONE)
    commit(app, "src/a.py", "1\n", push=True)
    commit(app, "src/b.py", "1\n", push=True)
    # The build session edits a tracked file, then ends before its first commit (closed laptop, usage limit).
    assert wave(tmp_path, build="echo work > src/b.py")[0] == {"T-1": "failed"}
    edited = tmp_path / "app-worktrees" / "T-1" / "src" / "b.py"
    assert edited.read_text() == "work\n"
    commit(app, "src/a.py", "2\n", push=True)  # the owner merges another PR: main changes a file that the plan names
    wave(tmp_path, implementme=QUESTION)
    assert edited.exists() and edited.read_text() == "work\n", "the wave deleted changes that were not committed"


def test_loss_new_files_of_a_build_that_are_not_in_git_stay(tmp_path):
    sandbox(tmp_path, ONE)
    # The session wrote a new file, removed IMPLEMENTME.md (build step 7) and ended before `git add`.
    assert wave(tmp_path, build="echo work > new.py && rm IMPLEMENTME.md")[0] == {"T-1": "failed"}
    new = tmp_path / "app-worktrees" / "T-1" / "new.py"
    assert new.read_text() == "work\n"
    wave(tmp_path, implementme=QUESTION)
    assert new.exists(), "lost_build ignores files that are not in git, so the new start deleted the file"


# --- DEFECT: plan_stale does not see a file that main renamed ---

def test_defect_a_plan_is_stale_when_main_renames_a_file_that_it_names(tmp_path):
    app = sandbox(tmp_path, ONE)
    commit(app, "src/a.py", "".join(f"line {n}\n" for n in range(30)), push=True)
    wt = tmp_path / "wt"
    git(app, "worktree", "add", "-q", "--detach", str(wt), "origin/main")
    planned_on = git(wt, "rev-parse", "HEAD").strip()
    git(app, "mv", "src/a.py", "src/renamed.py")
    git(app, "commit", "-q", "-m", "rename")
    git(app, "push", "-q")
    git(wt, "fetch", "-q", "origin")
    implementme = "## Files\n- touch: `src/a.py` (edit): x\n## Questions\n- none\n"
    assert worktrees.plan_stale(wt, "origin/main", implementme, planned_on), "main renamed src/a.py, but the plan counts as valid"


def test_safe_a_plan_is_stale_when_main_deletes_a_file_that_it_names(tmp_path):
    app = sandbox(tmp_path, ONE)
    commit(app, "src/a.py", "1\n", push=True)
    wt = tmp_path / "wt"
    git(app, "worktree", "add", "-q", "--detach", str(wt), "origin/main")
    planned_on = git(wt, "rev-parse", "HEAD").strip()
    git(app, "rm", "-q", "src/a.py")
    git(app, "commit", "-q", "-m", "delete")
    git(app, "push", "-q")
    git(wt, "fetch", "-q", "origin")
    assert worktrees.plan_stale(wt, "origin/main", "## Files\n- touch: `src/a.py` (edit): x\n## Questions\n- none\n", planned_on)


# --- update_branch and the plan.md conflict solver ---

PLAN = "### Chunk 1: A | status: ready\n- [ ] T-1: One (after: none)\n- [ ] T-2: Two (after: none)\n"


def two_prs(tmp_path, plan=PLAN):
    """main has the check of T-1. The branch t-2-x has the check of T-2 and one code file. Return (app, the bare remote)."""
    app = sandbox(tmp_path, plan)
    git(app, "checkout", "-q", "-b", "t-2-x")
    commit(app, "src/n2.py", "2\n")
    commit(app, "plan.md", plan.replace("[ ] T-2:", "[x] T-2:"), "T-2: done")
    git(app, "push", "-q", "-u", "origin", "t-2-x")
    git(app, "checkout", "-q", "main")
    commit(app, "plan.md", plan.replace("[ ] T-1:", "[x] T-1:"), "T-1 (#1)", push=True)
    git(app, "fetch", "-q", "origin")
    return app, tmp_path / "app.git"


def test_safe_the_solver_keeps_both_checks_and_the_code_of_the_pr(tmp_path):
    app, remote = two_prs(tmp_path)
    assert worktrees.update_branch(app, tmp_path / "app-worktrees" / "update-T-2", "t-2-x") is None
    assert git(remote, "show", "t-2-x:plan.md") == PLAN.replace("[ ]", "[x]").replace("ready", "done")
    assert git(remote, "show", "t-2-x:src/n2.py") == "2\n"


def test_defect_the_solver_keeps_each_byte_of_the_plan_of_main_that_it_does_not_check(tmp_path):
    plan = "\n" + PLAN + "\n### Later\n- an idea\n\n\n"  # a blank line at the start and two at the end
    app, remote = two_prs(tmp_path, plan)
    assert worktrees.update_branch(app, tmp_path / "app-worktrees" / "update-T-2", "t-2-x") is None
    assert git(remote, "show", "t-2-x:plan.md") == plan.replace("[ ]", "[x]").replace("ready", "done"), "the solver changed blank lines of plan.md"


def test_safe_a_pr_that_changes_more_in_the_plan_goes_to_the_owner(tmp_path):
    app = sandbox(tmp_path, PLAN)
    git(app, "checkout", "-q", "-b", "t-2-x")
    commit(app, "plan.md", PLAN.replace("[ ] T-2: Two", "[x] T-2: Two, with a note of the owner"))
    git(app, "push", "-q", "-u", "origin", "t-2-x")
    head = git(app, "rev-parse", "HEAD").strip()
    git(app, "checkout", "-q", "main")
    commit(app, "plan.md", PLAN.replace("[ ] T-1:", "[x] T-1:"), "T-1 (#1)", push=True)
    git(app, "fetch", "-q", "origin")
    assert "plan.md" in worktrees.update_branch(app, tmp_path / "app-worktrees" / "update-T-2", "t-2-x")
    assert git(tmp_path / "app.git", "rev-parse", "t-2-x").strip() == head
    assert not (tmp_path / "app-worktrees" / "update-T-2").exists()


def test_safe_a_commit_that_the_owner_pushed_to_the_branch_is_never_overwritten(tmp_path):
    app, remote = two_prs(tmp_path)
    owner = tmp_path / "owner"
    git(tmp_path, "clone", "-q", str(remote), str(owner))
    git(owner, "checkout", "-q", "t-2-x")
    pushed = commit(owner, "src/owner.py", "owner\n", "the owner adds a fix", push=True)  # after the last fetch of the wave
    try:
        worktrees.update_branch(app, tmp_path / "app-worktrees" / "update-T-2", "t-2-x")
    except worktrees.Stop:
        pass  # git refused the push: the next look fetches and tries again
    assert git(remote, "rev-parse", "t-2-x").strip() == pushed
    git(app, "fetch", "-q", "origin")
    assert worktrees.update_branch(app, tmp_path / "app-worktrees" / "update-T-2", "t-2-x") is None
    assert git(remote, "show", "t-2-x:src/owner.py") == "owner\n"


def test_safe_a_file_that_main_renamed_and_the_pr_changed_goes_through_git(tmp_path):
    app = sandbox(tmp_path, PLAN)
    commit(app, "src/a.py", "".join(f"line {n}\n" for n in range(30)), push=True)
    git(app, "checkout", "-q", "-b", "t-2-x")
    commit(app, "src/a.py", "".join(f"line {n}\n" for n in range(30)) + "new line of the PR\n")
    git(app, "push", "-q", "-u", "origin", "t-2-x")
    git(app, "checkout", "-q", "main")
    git(app, "mv", "src/a.py", "src/b.py")
    git(app, "commit", "-q", "-m", "rename")
    git(app, "push", "-q")
    git(app, "fetch", "-q", "origin")
    assert worktrees.update_branch(app, tmp_path / "app-worktrees" / "update-T-2", "t-2-x") is None
    assert git(tmp_path / "app.git", "show", "t-2-x:src/b.py").endswith("new line of the PR\n")


def test_safe_a_file_that_main_deleted_and_the_pr_changed_goes_to_the_owner(tmp_path):
    app = sandbox(tmp_path, PLAN)
    commit(app, "src/a.py", "1\n", push=True)
    git(app, "checkout", "-q", "-b", "t-2-x")
    head = commit(app, "src/a.py", "2\n")
    git(app, "push", "-q", "-u", "origin", "t-2-x")
    git(app, "checkout", "-q", "main")
    git(app, "rm", "-q", "src/a.py")
    git(app, "commit", "-q", "-m", "delete")
    git(app, "push", "-q")
    git(app, "fetch", "-q", "origin")
    assert "src/a.py" in worktrees.update_branch(app, tmp_path / "app-worktrees" / "update-T-2", "t-2-x")
    assert git(tmp_path / "app.git", "rev-parse", "t-2-x").strip() == head


# --- move_to and earlier_build ---

def planned(tmp_path):
    """A worktree as the planning session leaves it: branch t-1-x on the first main, IMPLEMENTME.md not in git. main then gets one commit."""
    app = sandbox(tmp_path, ONE)
    commit(app, "src/a.py", "1\n", push=True)
    wt = tmp_path / "app-worktrees" / "T-1"
    git(app, "worktree", "add", "-q", "--detach", str(wt), "origin/main")
    planned_on = git(wt, "rev-parse", "HEAD").strip()
    git(wt, "checkout", "-q", "-b", "t-1-x")
    (wt / "IMPLEMENTME.md").write_text("the plan\n")
    commit(app, "src/a.py", "2\n", push=True)
    git(app, "fetch", "-q", "origin")
    return app, wt, planned_on


def test_safe_move_to_keeps_the_plan_and_changes_that_do_not_conflict(tmp_path):
    app, wt, _ = planned(tmp_path)
    (wt / "notes.txt").write_text("a note of the owner\n")
    assert worktrees.move_to(wt, "origin/main")
    assert (wt / "IMPLEMENTME.md").read_text() == "the plan\n" and (wt / "notes.txt").read_text() == "a note of the owner\n"
    assert (wt / "src" / "a.py").read_text() == "2\n"


def test_safe_move_to_refuses_when_a_change_that_is_not_committed_conflicts(tmp_path):
    app, wt, planned_on = planned(tmp_path)
    (wt / "src" / "a.py").write_text("a change of the owner\n")
    assert not worktrees.move_to(wt, "origin/main")
    assert (wt / "src" / "a.py").read_text() == "a change of the owner\n" and git(wt, "rev-parse", "HEAD").strip() == planned_on


def test_safe_move_to_refuses_when_main_adds_a_file_that_is_in_the_folder_and_not_in_git(tmp_path):
    app, wt, _ = planned(tmp_path)
    (wt / "src" / "new.py").write_text("a file of the owner\n")
    commit(app, "src/new.py", "main\n", push=True)
    git(app, "fetch", "-q", "origin")
    assert not worktrees.move_to(wt, "origin/main")
    assert (wt / "src" / "new.py").read_text() == "a file of the owner\n"


def test_safe_a_commit_in_the_folder_counts_as_an_earlier_build_so_no_reset(tmp_path):
    app, wt, planned_on = planned(tmp_path)
    commit(wt, "src/c.py", "work\n")
    assert worktrees.earlier_build(wt, "origin/main", planned_on)
    assert not worktrees.earlier_build(tmp_path / "app-worktrees" / "T-1", "origin/main", git(wt, "rev-parse", "HEAD").strip())  # the head is the planned commit


# --- the main folder of the owner ---

def test_safe_the_owner_on_main_keeps_changes_and_commits_that_are_not_pushed(tmp_path):
    app = sandbox(tmp_path, ONE)
    commit(app, "src/a.py", "1\n", push=True)
    other = tmp_path / "second"
    git(tmp_path, "clone", "-q", str(tmp_path / "app.git"), str(other))
    commit(other, "src/a.py", "2\n", push=True)  # origin/main is ahead of the main folder
    local = commit(app, "src/local.py", "local\n", "a commit that is not pushed")
    (app / "src" / "a.py").write_text("not committed\n")
    (app / "scratch.txt").write_text("not in git\n")
    git(app, "stash", "push", "-q", "-m", "kept", "--", "src/a.py")
    (app / "src" / "a.py").write_text("not committed\n")
    states, _, _ = wave(tmp_path, implementme=QUESTION)
    assert states == {"T-1": "needs you"}
    assert git(app, "rev-parse", "HEAD").strip() == local and git(app, "branch", "--show-current").strip() == "main"
    assert (app / "src" / "a.py").read_text() == "not committed\n" and (app / "scratch.txt").read_text() == "not in git\n"
    assert "kept" in git(app, "stash", "list")


# --- git worktree prune ---

def test_loss_a_worktree_of_the_owner_on_a_disk_that_is_not_connected_stays_known(tmp_path):
    app = sandbox(tmp_path, ONE)
    disk = tmp_path / "disk" / "side-work"
    git(app, "worktree", "add", "-q", "-b", "side-work", str(disk), "main")
    (disk / "staged.py").write_text("staged, not committed\n")
    git(disk, "add", "staged.py")
    shutil.move(str(tmp_path / "disk"), str(tmp_path / "unplugged"))  # the disk is not connected during the wave
    wave(tmp_path, implementme=QUESTION)
    shutil.move(str(tmp_path / "unplugged"), str(tmp_path / "disk"))
    r = subprocess.run(["git", "status", "--porcelain"], cwd=disk, capture_output=True, text=True)
    assert r.returncode == 0 and "A  staged.py" in r.stdout, f"`git worktree prune` deleted the record of the worktree: {r.stderr}"


# --- submodules (git 2.50 removes a worktree with a submodule when it gets --force) ---

def test_safe_a_folder_with_a_submodule_does_not_stop_the_next_wave(tmp_path):
    app = sandbox(tmp_path, ONE)
    allow = ("-c", "protocol.file.allow=always")
    git(app, *allow, "submodule", "add", "-q", str(tmp_path / "other.git"), "lib")
    git(app, "commit", "-q", "-m", "add submodule")
    git(app, "push", "-q")
    # The planning session starts the submodule (its tests need it) and writes no IMPLEMENTME.md (usage limit).
    start = "git -c protocol.file.allow=always submodule update -q --init"
    assert wave(tmp_path, implementme=start)[0] == {"T-1": "failed"}
    states, out, _ = wave(tmp_path, implementme=QUESTION)
    assert states == {"T-1": "needs you"}, f"git cannot remove a worktree with a submodule, so the wave stops: {out}"


def test_a_plan_branch_that_shipit_cannot_prove_merged_stays_with_a_true_line(tmp_path):
    """The owner accepted a suggestion on GitHub, so the head of the merged plan PR is not on this Mac."""
    app = sandbox(tmp_path, ONE.replace("ready", "draft"))
    git(app, "checkout", "-q", "-b", "plan-chunk-1")
    commit(app, "plan.md", ONE, "Plan: chunk 1 ready")
    git(app, "push", "-q", "-u", "origin", "plan-chunk-1")
    git(app, "checkout", "-q", "main")
    commit(app, "plan.md", ONE, "Plan: chunk 1 ready (#1)", push=True)  # the squash commit
    git(app, "push", "-q", "origin", "--delete", "plan-chunk-1")
    states, _, _ = wave(tmp_path, implementme=QUESTION, head_pr="echo " + "1" * 40)
    assert states == {"chunk 1": "old plan branch", "T-1": "needs you"}


def test_a_plan_is_stale_when_main_changes_a_decision_that_it_names(tmp_path):
    app = sandbox(tmp_path, ONE)
    row = "| Data | D-7 | {} | - |\n| Stack | D-1 | Python | - |\n"
    commit(app, "docs/decisions.md", row.format("SQLite"), push=True)
    wt = tmp_path / "wt"
    git(app, "worktree", "add", "-q", "--detach", str(wt), "origin/main")
    planned_on = git(wt, "rev-parse", "HEAD").strip()
    commit(app, "docs/decisions.md", row.format("MySQL"), push=True)
    git(wt, "fetch", "-q", "origin")
    plan = "## Decisions that apply\n- {}: why\n\n## Files\n- touch: `src/a.py` (edit): x\n"
    assert worktrees.plan_stale(wt, "origin/main", plan.format("D-7"), planned_on)
    assert not worktrees.plan_stale(wt, "origin/main", plan.format("D-1"), planned_on), "its rule is the same"
