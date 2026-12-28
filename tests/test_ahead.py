"""Free tests for skills/shipit/ahead.py. Run: uv run --with pytest pytest -q tests/test_ahead.py"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
from ahead import draft_chunks, owner_tasks, page, problems, report  # noqa: E402

PLAN = """# App

### In force
| Area | Decision | In short | Replaces / amends |
|---|---|---|---|
| Stack | D-1, D-2 | Python | none |
| Data | D-7 | SQLite | replaces D-3 |

## Chunks
Item order and waves: `(after: T-a, T-b)` at the end of an item line names the items it needs.

### Chunk 3: Feeds | status: done
The feeds exist.
- [x] T-9: Feed list

### Chunk 4: Collect | status: ready
- [x] Grill session (`/irs:grill chunk 4`)
- [x] Architecture session (`/irs:architecture chunk 4`)
- [x] T-11: Store: a | done: b (after: none)

- [ ] T-12: Topic id: the API returns the topic id | done: a call shows it (after: T-11)

### Chunk 5: Ideas | status: draft
Makes ideas.

Questions (for this chunk's sessions; none left before /irs:ready):
- E-7: which topics get ideas?
- E-8 (waits for T-12): how long is the answer?

- [x] Grill session (`/irs:grill chunk 5`)
- [ ] Architecture session (`/irs:architecture chunk 5`)
- [ ] T-20: Idea list: ideas for one topic id | done: a call shows them (after: T-12) (rests on T-12: it returns the topic id (a number) in the JSON)

### Chunk 6: Publish | status: draft
- [ ] Grill session (`/irs:grill chunk 6`)
- [ ] Architecture session (`/irs:architecture chunk 6`)

### Chunk 7: Mail | status: draft
- [x] Grill session (`/irs:grill chunk 7`)
- [x] Architecture session (`/irs:architecture chunk 7`)

### Later
- E-99: not a chunk
"""


def test_each_draft_chunk_gets_its_next_session_and_its_open_questions():
    assert [(c["n"], c["name"], c["next"], c["questions"]) for c in draft_chunks(PLAN)] == [
        (5, "Ideas", "architecture", 2), (6, "Publish", "grill", 0), (7, "Mail", "ready", 0)]


def now(plan, folder="/w", **more):
    return page(plan, Path(folder), Path(folder) / ".git", **more)


def test_the_page_gives_the_command_that_starts_each_session():
    text = now(PLAN, "/work/my app")
    assert "1. Choose the design: Ideas\n" in text and "2 questions so far." in text and "cd '/work/my app' && " in text and text.count(" architecture 'chunk 5'") == 1
    assert " grill 'chunk 6'" in text and "PROBLEMS" not in text
    assert "Mail" not in text  # the next 2 only: a plan for a far chunk often changes
    assert " ready 'chunk 7'" in report(PLAN, Path("/w"), 7)


def test_an_open_window_needs_no_command():
    text = now(PLAN, window=(True, "It is open."))
    assert "It is open." in text and "after the first one" in text and " grill '" not in text and "cd " not in text
    assert "No window." in now(PLAN, window=(False, "No window.")) and " architecture 'chunk 5'" in now(PLAN, window=(False, "No window."))


def test_one_chunk_only():
    text = report(PLAN, Path("/w"), chunk=6)
    assert "Chunk 6" in text and "Chunk 5" not in text and "Chunk 7" not in text


def test_no_draft_chunk_and_an_old_plan_with_no_mark():
    old = PLAN.split("### Chunk 5")[0]
    assert report(old, Path("/w"), 5) == "No draft chunk: nothing to answer now." == now(old).strip() and problems(old) == []


def test_a_mark_is_safe_when_the_after_mark_names_the_same_item():
    assert problems(PLAN) == []
    no_mark = PLAN.replace("(after: T-12) (rests on", "(rests on")  # no after: mark = after the item above it in plan.md, here T-12
    assert problems(no_mark) == []


def test_a_mark_without_its_after_mark_is_a_problem():
    bad = PLAN.replace("(after: T-12) (rests on", "(after: none) (rests on")
    assert problems(bad) == ["T-20 rests on T-12, but it is not after T-12. It can build before T-12 exists."]
    assert problems(bad, chunk=6) == [] and "Problems:\n- T-20 rests on T-12" in report(bad, Path("/w"), 5) and "  - T-20 rests on T-12" in now(bad)


def test_a_mark_on_an_item_that_was_removed_is_a_problem():
    gone = PLAN.replace("- [ ] T-12: Topic id: the API returns the topic id | done: a call shows it (after: T-11)\n", "")
    assert problems(gone) == ["T-20 rests on T-12, which is not in plan.md. Ask the question again."]


def test_a_mark_on_a_merged_item_asks_for_a_check_in_the_code():
    merged = PLAN.replace("- [ ] T-12:", "- [x] T-12:")
    ready = merged.replace("### Chunk 5: Ideas | status: draft", "### Chunk 5: Ideas | status: ready")
    assert problems(ready) == [] and problems(ready, chunk=5)  # the planning session of a ready item checks it; /irs:ready shows it
    assert problems(merged) == ["T-20 rests on T-12, and T-12 is merged. Check the fact in the code, then remove the mark."]
    assert problems(merged.replace("- [ ] T-20:", "- [x] T-20:")) == []  # the item itself is done: nothing to check


def test_a_chunk_with_both_sessions_done_and_a_question_left_goes_to_architecture():
    late = PLAN.replace("### Chunk 7: Mail | status: draft\n", "### Chunk 7: Mail | status: draft\n- E-9: which sender?\n- E-10 (answered): yes\n")
    assert draft_chunks(late)[2]["next"] == "architecture" and draft_chunks(late)[2]["questions"] == 1


def test_a_mark_on_a_decision_is_safe_while_it_is_in_force():
    for_d = lambda d: PLAN.replace("(rests on T-12: it returns", f"(rests on {d}: it returns")  # noqa: E731
    assert problems(for_d("D-2")) == [] and problems(for_d("D-7")) == []
    assert problems(for_d("D-3")) == ["T-20 rests on D-3, which is not in force any more. Ask the question again."]
    assert problems(for_d("collector D-74")) == []  # another repo: the planning session checks it


def test_a_mark_on_a_decision_reads_docs_decisions_md_when_the_app_has_it():
    moved = PLAN.replace("(rests on T-12: it returns", "(rests on D-7: it returns")
    row = "| Data | {} | SQLite | - |\n"
    assert problems(moved, decisions=row.format("D-7")) == []
    assert problems(moved, decisions=row.format("D-8")) == ["T-20 rests on D-7, which is not in force any more. Ask the question again."]


def test_owner_tasks_that_can_be_done_now(tmp_path):
    plan = PLAN.replace("### Chunk 5", "- [ ] T-14: Make the account (owner task): do x | done: y (after: T-11)\n\n- [ ] T-15: Add the key (owner task): do x | done: y (after: T-12)\n\n### Chunk 5")
    assert [i["id"] for i in owner_tasks(plan)] == ["T-14"]
    assert "3. Make the account\n" in now(plan) and "writes the steps at the end" in now(plan)
    (tmp_path / ".git" / "shipit").mkdir(parents=True)
    (tmp_path / ".git" / "shipit" / "owner-T-14.json").write_text(json.dumps({"guide": {"time": "1 hour. Or more.", "steps": [1, 2]}}))
    (tmp_path / ".git" / "shipit" / "owner-T-14.txt").touch()
    assert "1 hour. All 3 steps (q closes them):\n     less .git/shipit/owner-T-14.txt" in now(plan, tmp_path)


@pytest.mark.parametrize("mark", ["(rests on T-12, T-99: f)", "(rests on T-12 and D-3: f)", "(Rests on T-12: f)", "(rests on T-12 - f)", "(rests on T-12 : f)", "( rests on T-12: f)", "(rests on the API: f)"])
def test_a_mark_in_another_form_is_a_problem(mark):
    found = problems(PLAN.replace("(rests on T-12: it returns the topic id (a number) in the JSON)", mark))
    assert len(found) == 1 and found[0].startswith("T-20 has a mark that cannot be read")


def test_two_marks_and_a_needed_item_two_steps_before_are_safe():
    plan = PLAN.replace("(rests on T-12:", "(rests on D-2: f) (rests on T-12:")
    assert problems(plan) == []
    far = PLAN.replace("### Chunk 6", "- [ ] T-21: Far: x | done: y (after: T-20) (rests on T-12: f)\n\n### Chunk 6")
    assert problems(far) == []


def test_a_chunk_with_an_open_plan_branch_waits_for_its_plan_pr():
    text = now(PLAN, branches=["plan-chunk-5"])
    assert "Merge the plan PR: Ideas\n" in text and "git branch -D plan-chunk-5" in text and "architecture 'chunk 5'" not in text


def test_no_plan_gives_one_line(tmp_path):
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "skills" / "shipit" / "ahead.py")], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 1 and r.stderr.startswith("No plan.md in") and "Traceback" not in r.stderr


SHIPIT = Path(__file__).resolve().parents[1] / "skills" / "shipit"
CHUNK = "### Chunk {n}: C{n} | status: {status}\n- [{g}] Grill session (`/irs:grill chunk {n}`)\n- [{a}] Architecture session (`/irs:architecture chunk {n}`)\n\n"
# It does what each session does to the repo, and writes down its start.
FAKE_ROLES = """import pathlib, subprocess, sys
role, chunk = sys.argv[1:]
n = chunk.split()[1]
with open("../calls", "a") as f: f.write(f"{role} {n}\\n")
p = pathlib.Path("plan.md"); head, mark, rest = p.read_text().partition(f"### Chunk {n}:")
if pathlib.Path("../lazy").exists():
    pathlib.Path("../lazy").unlink(); sys.exit()
git = lambda *a: subprocess.run(["git", *a], check=True, capture_output=True)
if role in ("grill", "architecture"):
    p.write_text(head + mark + rest.replace(f"[ ] {role.capitalize()}", f"[x] {role.capitalize()}", 1))
else:
    git("checkout", "-q", "-b", f"plan-chunk-{n}")
    p.write_text(head + mark + rest.replace("status: draft", "status: ready", 1))
    git("commit", "-qam", "plan"); git("checkout", "-q", "main")
"""

NO_GH = "#!/bin/sh\necho 'gh cannot reach GitHub' >&2\nexit 1\n"
# A plan PR of only plan.md for each local plan branch. A merge puts the branch on main of the remote and deletes it, as GitHub does.
MERGING_GH = """#!/bin/sh
case "$1 $2" in
"pr list") echo '[{"number": 5, "headRefOid": "x", "files": [{"path": "plan.md"}]}]' ;;
"pr merge") b=$(git for-each-ref --format='%(refname:short)' 'refs/heads/plan-chunk-*' | head -1)
  git push -q origin "$b:main" && git branch -q -D "$b" ;;
esac
"""


def window(tmp_path, *chunks, gh=NO_GH, **env_more):
    """A repo with a remote, the fake roles.py, a fake gh and a copy of ahead.py next to it."""
    def git(*a, cwd=tmp_path / "app"):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True)
    git("init", "-q", "--bare", "-b", "main", "app.git", cwd=tmp_path)
    git("clone", "-q", "app.git", "app", cwd=tmp_path)
    git("checkout", "-q", "-B", "main")
    (tmp_path / "app" / "plan.md").write_text("".join(CHUNK.format(n=n, status=s, g=" ", a=" ") for n, s in chunks))
    for x in (["add", "."], ["commit", "-qm", "start"], ["push", "-qu", "origin", "main"]):
        git(*x)
    clone = tmp_path / ".claude" / "plugins" / "marketplaces" / "irskills" / "skills" / "shipit"
    clone.mkdir(parents=True)
    (clone / "roles.py").write_text(FAKE_ROLES)
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "open").write_text('#!/bin/sh\necho "$1" >> "$HOME/opened"\n')
    (tmp_path / "bin" / "open").chmod(0o755)
    (tmp_path / "bin" / "gh").write_text(gh)
    (tmp_path / "bin" / "gh").chmod(0o755)
    env = {**os.environ, "TERM_PROGRAM": "", "HOME": str(tmp_path), "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", **{f"GIT_{w}_{k}": "t@t" for w in ("AUTHOR", "COMMITTER") for k in ("NAME", "EMAIL")}, **env_more}
    return git, lambda *a, **k: subprocess.Popen([sys.executable, str(SHIPIT / "ahead.py"), *a], cwd=tmp_path / "app", env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **k)


def test_a_window_runs_each_session_and_waits_for_the_plan_pr(tmp_path):
    git, ahead = window(tmp_path, (1, "ready"), (2, "draft"), (3, "draft"))
    p = ahead("--session")
    for line in p.stdout:
        if line.startswith("Merge the plan PR of chunk 2"):
            break
    assert (tmp_path / "calls").read_text().split("\n")[:-1] == ["grill 2", "architecture 2", "ready 2"]
    # Another window does not start, and --open opens none.
    assert "already open" in ahead("--session").communicate()[1]
    assert "already open" in ahead("--open").communicate()[0] or sys.platform != "darwin"
    assert not (tmp_path / "opened").exists()
    git("push", "-q", "origin", "plan-chunk-2:main")  # the owner merges the plan PR
    out, err = p.communicate("\n")  # Enter. Then the plan PR of chunk 3 is open, and no more Enter comes
    assert (tmp_path / "calls").read_text().split("\n")[3:-1] == ["grill 3", "architecture 3", "ready 3"]
    assert "Merge the plan PR of chunk 3" in out and "Stopped" in err and "Traceback" not in err


def test_a_window_merges_each_plan_pr_and_starts_the_next_chunk_once(tmp_path):
    _, ahead = window(tmp_path, (2, "draft"), (3, "draft"), gh=MERGING_GH)
    out, err = ahead("--session").communicate("", timeout=60)
    assert (tmp_path / "calls").read_text().split("\n")[:-1] == ["grill 2", "architecture 2", "ready 2", "grill 3", "architecture 3", "ready 3"]
    assert "shipit merged the plan PR of chunk 2 (#5)" in out and "No draft chunk is left" in out and "Merge the plan PR" not in out and "Traceback" not in err


def test_a_session_that_is_not_finished_opens_again_only_after_enter(tmp_path):
    _, ahead = window(tmp_path, (2, "draft"))
    (tmp_path / "lazy").touch()
    out, _ = ahead("--session").communicate("")
    assert (tmp_path / "calls").read_text() == "grill 2\n" and "/irs:grill for chunk 2 is not finished" in out


@pytest.mark.skipif(sys.platform != "darwin", reason="a window on the Mac")
def test_open_starts_a_window_that_runs_the_sessions(tmp_path):
    _, ahead = window(tmp_path, (2, "draft"))
    out, err = ahead("--open").communicate()
    assert "Answer questions: C2\n" in out and "new window of the Terminal app" in out and not err
    script = (tmp_path / "opened").read_text().strip()
    subprocess.run([script], stdin=subprocess.DEVNULL, capture_output=True, env={"HOME": str(tmp_path), **{f"GIT_{w}_{k}": "t@t" for w in ("AUTHOR", "COMMITTER") for k in ("NAME", "EMAIL")}})
    assert (tmp_path / "calls").read_text() == "grill 2\narchitecture 2\nready 2\n"


def test_no_draft_chunk_opens_no_window(tmp_path):
    _, ahead = window(tmp_path, (1, "ready"))
    assert ahead("--open").communicate() == ("\nNo draft chunk: nothing to answer now.\n", "") and not (tmp_path / "opened").exists()


@pytest.mark.skipif(sys.platform != "darwin", reason="a window on the Mac")
def test_in_vscode_the_extension_opens_the_terminal_and_the_terminal_app_is_the_backup(tmp_path):
    _, ahead = window(tmp_path, (2, "draft"), TERM_PROGRAM="vscode")
    folder, p = tmp_path / ".claude" / "shipit-split", ahead("--open")
    while not (found := list(folder.glob("*.json"))):  # this loop is the extension
        assert p.poll() is None
        time.sleep(0.02)
    request = json.loads(found[0].read_text())
    found[0].unlink()
    assert "new terminal beside this one" in p.communicate()[0] and not (tmp_path / "opened").exists()
    assert p.pid in request["pids"] and os.getpid() in request["pids"] and Path(request["script"]).exists()
    # No extension takes the request.
    assert "new window of the Terminal app" in ahead("--open").communicate()[0]
    assert (tmp_path / "opened").exists() and not list(folder.iterdir())


def test_a_plan_pr_that_is_merged_already_needs_no_enter(tmp_path):
    git, ahead = window(tmp_path, (2, "draft"), (3, "draft"))
    ahead("--session").communicate("")  # it stops at the plan PR of chunk 2
    git("push", "-q", "origin", "plan-chunk-2:main")
    if sys.platform == "darwin":
        assert "waits until you merge it" in ahead("--open").communicate()[0]
    out, _ = ahead("--session").communicate("")
    assert "plan PR of chunk 2" not in out and "Chunk 3 (C3): /irs:grill" in out


@pytest.mark.skipif(sys.platform != "darwin", reason="a window on the Mac")
def test_an_error_with_vscode_still_opens_the_terminal_app(tmp_path):
    _, ahead = window(tmp_path, (2, "draft"), TERM_PROGRAM="vscode")
    (tmp_path / ".claude" / "shipit-split").write_text("a file, not a folder")
    out, err = ahead("--open").communicate()
    assert "new window of the Terminal app" in out and not err and (tmp_path / "opened").exists()


# The plan PR merges as in MERGING_GH. `../heads` holds the branches of the open item PRs.
BUILDING_GH = """#!/bin/sh
case "$*" in
"repo view"*) echo 'Me/App' ;;
"pr list"*--head*) echo '[{"number": 5, "headRefOid": "x", "files": [{"path": "plan.md"}]}]' ;;
"pr list"*in:title*) cat ../other ;;
"pr list"*) cat ../heads 2>/dev/null || echo '[]' ;;
"pr merge"*) b=$(git for-each-ref --format='%(refname:short)' 'refs/heads/plan-chunk-*' | head -1)
  git push -q origin "$b:main" && git branch -q -D "$b" ;;
esac
"""
ITEMS = "- [ ] T-1: One: x | done: y (after: none)\n\n- [ ] T-2: Two: x | done: y (after: T-1)\n\n"
mac = pytest.mark.skipif(sys.platform != "darwin", reason="a window on the Mac")


def building(tmp_path, *chunks, items_in=1):
    """A window() whose chunk `items_in` has two items: T-2 needs T-1."""
    git, ahead = window(tmp_path, *chunks, gh=BUILDING_GH)
    plan = tmp_path / "app" / "plan.md"
    head, mark, rest = plan.read_text().partition(f"### Chunk {items_in}:")
    plan.write_text(head + mark + rest.replace("\n\n", f"\n\n{ITEMS}", 1))
    git("commit", "-qam", "items")
    git("push", "-q")
    return git, ahead


def opened(tmp_path):
    """The number of terminals that opened."""
    return len((tmp_path / "opened").read_text().splitlines()) if (tmp_path / "opened").exists() else 0


@mac
def test_a_chunk_that_becomes_ready_builds_and_the_next_grill_still_starts(tmp_path):
    _, ahead = building(tmp_path, (12, "draft"), (13, "draft"), items_in=12)
    out, err = ahead("--session").communicate("", timeout=60)
    assert "T-1 can build. shipit starts in a new window" in out and "T-2" not in out and "Traceback" not in err
    assert opened(tmp_path) == 1 and out.index("T-1 can build") < out.index("Chunk 13 (C13): /irs:grill")
    assert "roles.py shipit" in (tmp_path / "app" / ".git" / "shipit" / "build.command").read_text()


@mac
def test_the_last_draft_chunk_also_builds(tmp_path):
    _, ahead = building(tmp_path, (12, "draft"), items_in=12)
    out, _ = ahead("--session").communicate("", timeout=60)
    assert opened(tmp_path) == 1 and out.index("T-1 can build") < out.index("No draft chunk is left")


@mac
def test_items_of_an_older_chunk_build_when_a_grill_ends_and_not_at_the_start_of_the_window(tmp_path):
    _, ahead = building(tmp_path, (1, "ready"), (2, "draft"))
    out, _ = ahead("--session").communicate("", timeout=60)
    assert out.index("Chunk 2 (C2): /irs:grill") < out.index("T-1 can build") < out.index("Chunk 2 (C2): /irs:architecture")
    assert opened(tmp_path) == 1  # three sessions ended


@mac
def test_no_second_build_while_a_wave_runs_and_its_record_stays(tmp_path):
    import fcntl
    _, ahead = building(tmp_path, (12, "draft"), items_in=12)
    lock = tmp_path / ".claude" / "shipit" / "waves" / "me--app.lock"
    lock.parent.mkdir(parents=True)
    lock.write_text('{"pid": 1}')
    with lock.open("a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        out, _ = ahead("--session").communicate("", timeout=60)
        (tmp_path / "app" / ".git" / "shipit" / "wave-stop").touch()
        (tmp_path / "app" / "plan.md").write_text(CHUNK.format(n=13, status="draft", g=" ", a=" ") + (tmp_path / "app" / "plan.md").read_text())
        stopped, _ = ahead("--session").communicate("", timeout=60)
    assert "but you stopped it, so it starts no new item" in stopped
    assert "A build already runs. It also takes the new items." in out and not opened(tmp_path) and lock.read_text() == '{"pid": 1}'


@mac
def test_an_item_with_an_open_pr_or_that_waits_for_the_owner_starts_no_build(tmp_path):
    _, ahead = building(tmp_path, (1, "ready"), (2, "draft"))
    (tmp_path / "heads").write_text('[{"headRefName": "t-1-one"}]')
    out, _ = ahead("--session").communicate("", timeout=60)
    assert not opened(tmp_path) and "can build" not in out
    other = tmp_path / "b"
    other.mkdir()
    _, ahead = building(other, (1, "ready"), (2, "draft"))
    (other / "app-worktrees" / "T-1").mkdir(parents=True)
    (other / "app-worktrees" / "T-1" / "IMPLEMENTME.md").write_text("## Questions\n- which one?\n")
    out, _ = ahead("--session").communicate("", timeout=60)
    assert not opened(other) and "can build" not in out


@mac
def test_approve_plans_on_never_starts_a_build_by_itself(tmp_path):
    _, ahead = building(tmp_path, (12, "draft"), items_in=12)
    (tmp_path / "app" / ".git" / "irs-approve-plans").touch()
    out, _ = ahead("--session").communicate("", timeout=60)
    assert not opened(tmp_path) and "approve-plans is on" in out and "Start it yourself: cd " in out


@mac
def test_a_stopped_run_starts_again_only_for_a_chunk_that_became_ready(tmp_path):
    _, ahead = building(tmp_path, (1, "ready"), (2, "draft"))
    (tmp_path / "app" / ".git" / "shipit").mkdir()
    (tmp_path / "app" / ".git" / "shipit" / "wave-stop").touch()
    out, _ = ahead("--session").communicate("", timeout=60)
    assert "but you stopped the last run" in out and opened(tmp_path) == 1
    assert out.index("you stopped the last run") < out.index("/irs:ready. Type") < out.index("shipit starts in a new")


def test_a_github_error_does_not_stop_the_next_session(tmp_path):
    _, ahead = building(tmp_path, (1, "ready"), (2, "draft"))
    (tmp_path / "bin" / "gh").write_text(NO_GH)
    out, err = ahead("--session").communicate("", timeout=60)
    assert "shipit cannot see if an item can build" in out and "Chunk 2 (C2): /irs:architecture" in out and "Traceback" not in err


@mac
@pytest.mark.parametrize("state, windows, line", [("MERGED", 1, "T-2 can build"), ("OPEN", 0, "")])
def test_an_item_of_another_repo_counts_with_its_pr_there(tmp_path, state, windows, line):
    git, ahead = building(tmp_path, (1, "ready"), (2, "draft"))
    plan = tmp_path / "app" / "plan.md"
    plan.write_text(plan.read_text().replace("(after: none)", "(after: none) (repo: homelab)"))
    git("commit", "-qam", "repo")
    git("push", "-q")
    (tmp_path / "homelab" / ".git").mkdir(parents=True)
    (tmp_path / "other").write_text(json.dumps([{"state": state, "title": "T-1: One", "body": "plan.md is in Me/App. The next wave"}, {"state": "MERGED", "title": "T-1: Not this plan", "body": "plan.md is in Me/Else."}]))
    out, err = ahead("--session").communicate("", timeout=60)
    assert opened(tmp_path) == windows and line in out and "T-1 can build" not in out and "T-1, T-2" not in out and "Traceback" not in err
