"""Free unit tests for skills/shipit/wave.py. Run: uv run --with pytest pytest tests/test_wave.py"""
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import wave_lock  # noqa: E402
from failure_report import failure_report, has_report, save_failure_report, stopped_next  # noqa: E402
from implementme_md import bad_touch, compared, questions_none, touch_files  # noqa: E402
from plan_md import find_wave, parse_plan, plan_landed  # noqa: E402
from sessions import session_stats  # noqa: E402
from shell import Stop  # noqa: E402

PLAN = """
### Chunk 1: Done one | status: done
- [x] T-1: Old thing

### Chunk 2: Example | status: ready
- [x] Grill session (`/irs:grill chunk 2`)

- [ ] T-10: One: a | done: b (folders: src/)

- [ ] T-11: Two: a | done: b (folders: src/) (after: T-10)

- [ ] T-12: Three: a | done: b (folders: src/) (after: T-10)

- [ ] T-13: Four: a | done: b (folders: src/) (after: T-10)

- [ ] T-14: Five: a | done: b (folders: src/) (after: T-11, T-12, T-13)

### Chunk 3: Later | status: draft
- [ ] T-20: Not ready yet
"""


def wave_of(text, merged=frozenset()):
    return find_wave(parse_plan(text), merged)


def test_first_wave_is_the_item_with_no_open_dependency():
    assert wave_of(PLAN)[0] == ["T-10"]


def test_second_wave_is_the_three_independent_items():
    assert wave_of(PLAN.replace("[ ] T-10", "[x] T-10"))[0] == ["T-11", "T-12", "T-13"]


def test_last_item_waits_for_all_three():
    text = PLAN.replace("[ ] T-10", "[x] T-10").replace("[ ] T-11", "[x] T-11").replace("[ ] T-12", "[x] T-12")
    assert wave_of(text)[0] == ["T-13"]


def test_no_mark_means_after_the_item_above():
    text = "### Chunk 1: A | status: ready\n- [ ] T-1: a\n\n- [ ] T-2: b\n"
    assert wave_of(text)[0] == ["T-1"]


def test_after_none_runs_at_once():
    text = "### Chunk 1: A | status: ready\n- [ ] T-1: a\n\n- [ ] T-2: b (after: none)\n"
    assert wave_of(text)[0] == ["T-1", "T-2"]


def test_first_item_of_a_chunk_waits_for_the_chunk_above():
    text = "### Chunk 1: A | status: ready\n- [ ] T-1: a\n### Chunk 2: B | status: ready\n- [ ] T-2: b\n"
    assert wave_of(text)[0] == ["T-1"]


def test_owner_task_is_a_note_and_other_repo_item_is_in_the_wave():
    text = "### Chunk 1: A | status: ready\n- [ ] T-1: Account (owner task) (after: none)\n- [ ] T-2: Secret (repo: me/homelab) (after: none)\n"
    wave, notes, _, _ = wave_of(text)
    assert wave == ["T-2"]
    assert [(n["item"], n["state"]) for n in notes] == [("T-1", "owner task")]


OTHER = "### Chunk 1: A | status: ready\n- [ ] T-1: Chart (repo: homelab) (after: none)\n\n- [ ] T-2: Use it (after: T-1)\n"


def test_item_merged_in_other_repo_counts_as_done_and_is_ticked():
    wave, _, finished, tick = wave_of(OTHER, merged={"T-1"})
    assert wave == ["T-2"] and tick == ["T-1"] and finished == []


def test_item_not_merged_in_other_repo_blocks_its_dependents():
    wave, _, _, tick = wave_of(OTHER)
    assert wave == ["T-1"] and tick == []


def test_checked_item_is_not_ticked_again():
    assert wave_of(OTHER.replace("[ ] T-1", "[x] T-1"), merged={"T-1"})[3] == []


def test_unknown_dependency_blocks():
    wave, notes, _, _ = wave_of("### Chunk 1: A | status: ready\n- [ ] T-1: a (after: T-99)\n")
    assert wave == [] and notes[0]["state"] == "blocked"


def test_ready_chunk_with_every_item_checked_is_finished():
    assert wave_of("### Chunk 4: A | status: ready\n- [x] T-1: a\n")[2] == [4]


def test_done_chunk_with_full_item_lines_is_finished():
    assert wave_of("### Chunk 6: A | status: done\n- [x] T-1: a: b | done: c\n")[2] == [6]


def test_shortened_done_chunk_is_not_finished():
    assert wave_of("### Chunk 1: A | status: done\n- [x] T-1: a\n")[2] == []


def test_done_chunk_is_never_in_the_wave():
    assert wave_of("### Chunk 6: A | status: done\n- [ ] T-1: a | done: c\n")[0] == []


def test_touch_files_skip_plan_implementme_and_readme():
    text = "## Files\n- touch: `src/a.py` (edit): x\n- touch: `plan.md` (edit): tick\n- touch: `src/README.md` (edit): z\n- read: `src/b.py`: y\n"
    assert touch_files(text) == {"src/a.py"}


@pytest.mark.parametrize("line", ["- Touch: `src/a.py` (edit): x", "- **touch:** `src/a.py`", "- **touch**: `src/a.py`", "* touch: **`src/a.py`** (new)", "  - touch: `src/a.py`, see `run()`"])
def test_touch_line_in_another_form_is_read(line):
    assert touch_files(line) == {"src/a.py"} and bad_touch(line) is None


@pytest.mark.parametrize("text", ["", "## Files\n- read: `src/b.py`: y\n", "- touch: src/a.py (edit): x\n", "- touch:\n  - `src/a.py`\n",
                                  "- touch: `src/a.py`, src/b.py (edit)\n", "- touch: `src/a.py` (edit): x\n- touch: src/b.py (edit): `run()`\n"])
def test_a_plan_with_a_touch_line_that_cannot_be_read_is_never_no_files(text):
    assert bad_touch(text)


@pytest.mark.parametrize("text, none", [("- none", True), ("- None", True), ("None.", True), ("- none\n- which colour?", False), ("- none of the two?", False), ("", False)])
def test_questions_none_in_each_form(text, none):
    assert questions_none(f"## Questions\n{text}\n\n## Learn\n") is none


def test_touch_line_with_several_files_gives_each_file():
    text = "- touch: `tests/a.py`, `tests/b.py` and `tests/c.py` (edit): see `run()` in Tests.\n"
    assert touch_files(text) == {"tests/a.py", "tests/b.py", "tests/c.py"}


def test_questions_none():
    assert questions_none("## Questions\n- none\n\n## Learn\nx")
    assert questions_none("## Questions\nnone\n")
    assert not questions_none("## Questions\n- none of the options fit: which one?\n")
    assert not questions_none("# T-1: no such section\n")
    assert not questions_none("## Questions\n- Q-1: which one?\n")


def test_items_under_another_heading_are_not_in_the_chunk():
    text = "### Chunk 1: A | status: ready\n- [x] T-1: a\n### Later (after the first release)\n- [ ] T-9: someday\n"
    assert wave_of(text)[0] == [] and parse_plan(text)[0]["items"][-1]["id"] == "T-1"


def test_owner_task_prefix_form_is_an_owner_task():
    wave, notes, _, _ = wave_of("### Chunk 1: A | status: ready\n- [ ] T-17: Owner task: create the VM\n")
    assert wave == [] and notes[0]["state"] == "owner task"


def test_owner_task_in_the_item_text_is_not_an_owner_task():
    wave, _, _, _ = wave_of("### Chunk 1: A | status: ready\n- [ ] T-5: Runbook: the steps for each owner task | done: x\n")
    assert wave == ["T-5"]


def test_session_stats_reads_cost_calls_minutes_and_cache_lifetime():
    reply = {"total_cost_usd": 1.4729, "num_turns": 11, "duration_ms": 202579,
             "usage": {"cache_creation": {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": 73789}}}
    assert session_stats(reply) == {"usd": 1.47, "calls": 11, "minutes": 3.4, "cache": "1h"}
    reply["usage"]["cache_creation"] = {"ephemeral_5m_input_tokens": 5, "ephemeral_1h_input_tokens": 0}
    assert session_stats(reply)["cache"] == "5m"


def test_plan_landed_when_main_shows_the_chunk_ready_or_done():
    assert plan_landed(PLAN, 2) and plan_landed(PLAN, 1)


def test_plan_not_landed_when_main_shows_the_chunk_draft_or_has_no_such_chunk():
    assert not plan_landed(PLAN, 3) and not plan_landed(PLAN, 9)


def test_two_files_in_a_migrations_folder_overlap():
    assert compared(["src/app/migrations/004_a.sql"]) & compared(["src/app/migrations/004_b.sql"]) == {"src/app/migrations/"}
    assert not compared(["src/a.py"]) & compared(["src/b.py"]) and not compared(["src/README.md", "plan.md"])


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


OTHER_FIRST = """
### Chunk 2: Example | status: ready
- [ ] T-1: Shared: a | done: b (after: none) (repo: other)

- [ ] T-2: Here: a | done: b (after: T-1)
"""


def wave_run(tmp_path, plan, other_prs="[]"):
    """Run wave.py in repo `app`. main has `plan`.
    The fake claude logs its folder and arguments, and writes an IMPLEMENTME.md with a question, so no build starts."""
    app = tmp_path / "app"
    if not app.exists():
        for name in ("app", "other"):
            git(tmp_path, "init", "-q", "--bare", "-b", "main", f"{name}.git")
            git(tmp_path, "clone", "-q", f"{name}.git", name)
            git(tmp_path / name, "checkout", "-q", "-B", "main")
            (tmp_path / name / "plan.md").write_text(plan)
            git(tmp_path / name, "add", ".")
            git(tmp_path / name, "commit", "-q", "-m", "start")
            git(tmp_path / name, "push", "-q", "-u", "origin", "main")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    (tmp_path / "prs.json").write_text(other_prs)
    fakes = {
        "gh": f'case "$*" in "repo view"*) echo me/app;; *"--state all"*) cat "{tmp_path}/prs.json";; *) echo "[]";; esac',
        "claude": f'echo "$PWD $*" >> "{tmp_path}/claude.log"\nprintf "## Questions\\n- one\\n" > IMPLEMENTME.md\necho "{{}}"',
        "osascript": ":",
        "caffeinate": ":",
    }
    for name, body in fakes.items():
        (bin_dir / name).write_text(f"#!/bin/sh\n{body}\n")
        (bin_dir / name).chmod(0o755)
    script = Path(__file__).resolve().parents[1] / "skills" / "shipit" / "wave.py"
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "HOME": str(tmp_path),
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    r = subprocess.run([sys.executable, str(script)], cwd=app, env=env, capture_output=True, text=True)
    assert not r.stderr, r.stderr
    log = tmp_path / "claude.log"
    return json.loads(r.stdout), log.read_text().splitlines() if log.exists() else []


def test_item_of_another_repo_reads_the_plan_of_main(tmp_path):
    plan_folder = tmp_path / "app-worktrees" / "plan"
    out, log = wave_run(tmp_path, OTHER_FIRST)
    assert [(i["item"], i["state"]) for i in out["items"]] == [("T-1", "needs you")]
    assert "Found under Questions: " in out["items"][0]["detail"]
    assert f"plan={plan_folder}/plan.md" in log[0] and f"--add-dir {plan_folder}" in log[0]
    assert (plan_folder / "plan.md").read_text() == OTHER_FIRST

    pr = {"state": "MERGED", "title": "T-1: Shared", "body": "plan.md is in me/app.", "url": "u"}
    out, log = wave_run(tmp_path, OTHER_FIRST, json.dumps([pr]))
    assert {i["item"]: i["state"] for i in out["items"]} == {"T-1": "merged in other", "T-2": "needs you"}


def add_report(tmp_path, body):
    script = tmp_path / "add-report.sh"
    script.write_text(f"#!/bin/sh\n{body}\n")
    script.chmod(0o755)
    return script


def test_failure_report_has_the_template_headings_and_the_failure():
    template = (Path(__file__).resolve().parents[1] / "skills" / "shipit" / "report-template.md").read_text()
    text = failure_report("app", "T-1", "- [ ] T-1: Add x: do y | done: z", "shipit wrote no report.md", "usage limit\n## Not a heading", None, {"usd": 1.2}, "/r")
    headings = lambda t: [x for x in t.splitlines() if x.startswith("## ")]  # noqa: E731
    assert headings(text) == headings(template)
    assert "| result | not clean (shipit wrote no report.md) |" in text and "| item | T-1: Add x |" in text and "usage limit" in text and "usd 1.2" in text


def test_failure_report_is_saved_with_the_script_and_is_not_report_md(tmp_path):
    script = add_report(tmp_path, f'cp "$1" "{tmp_path}/saved-$2.md"; echo "{tmp_path}/saved-$2.md"')
    assert save_failure_report("text", tmp_path, "d-app-T-1", script) == f"failure report: {tmp_path}/saved-d-app-T-1.md"
    assert (tmp_path / "saved-d-app-T-1.md").read_text() == "text"
    assert not (tmp_path / "report.md").exists()


def test_failure_report_stays_local_when_the_script_is_missing_or_fails(tmp_path):
    local = tmp_path / "wave-failure.md"
    assert save_failure_report("text", tmp_path, "n", tmp_path / "none.sh") == f"failure report: {local}"
    assert "no space" in save_failure_report("text", tmp_path, "n", add_report(tmp_path, "echo no space >&2; exit 1"))
    assert local.read_text() == "text"


def test_failure_report_tells_when_it_is_not_pushed(tmp_path):
    script = add_report(tmp_path, 'echo "warning: x is saved but not pushed" >&2; echo /x')
    assert "not pushed" in save_failure_report("text", tmp_path, "n", script)


def test_report_of_an_earlier_run_does_not_count(tmp_path):
    assert not has_report(tmp_path, 100)
    (tmp_path / "report.md").write_text("x")
    os.utime(tmp_path / "report.md", (50, 50))
    assert not has_report(tmp_path, 100) and has_report(tmp_path, 40)


def test_refused_failure_report_is_sent_a_second_time(tmp_path):
    script = add_report(tmp_path, f'[ -f "{tmp_path}/seen" ] || {{ touch "{tmp_path}/seen"; echo refused >&2; exit 1; }}; echo /saved')
    assert save_failure_report("text", tmp_path, "n", script) == "failure report: /saved"


def test_next_step_of_a_stopped_item_fits_its_result():
    assert "open the PR" in stopped_next("T-1", "clean after round 1", "/w")
    assert "/irs:implementme T-1" in stopped_next("T-1", "andon", "/w")
    text = stopped_next("T-1", "not clean", "/w")
    assert "finish it" in text and "git worktree remove --force /w" in text and "/irs:retro T-1" in text


# Whole waves in temporary repos, with a fake claude and a fake gh.
ONE = "### Chunk 1: A | status: ready\n- [ ] T-1: One (after: none)\n"
TWO = ONE + "\n- [ ] T-2: Two (after: none)\n"
NO_QUESTIONS = "printf '## Files\\n- touch: `src/a.py`\\n## Questions\\n- none\\n' > IMPLEMENTME.md"
QUESTION = "printf '## Questions\\n- one\\n' > IMPLEMENTME.md"


def sandbox(tmp_path, plan):
    """Repos `app` and `other`, each with a remote. main of `app` has `plan`."""
    for name in ("app", "other"):
        git(tmp_path, "init", "-q", "--bare", "-b", "main", f"{name}.git")
        git(tmp_path, "clone", "-q", f"{name}.git", name)
        git(tmp_path / name, "checkout", "-q", "-B", "main")
        (tmp_path / name / "plan.md").write_text(plan)
        git(tmp_path / name, "add", ".")
        git(tmp_path / name, "commit", "-q", "-m", "start")
        git(tmp_path / name, "push", "-q", "-u", "origin", "main")
    return tmp_path / "app"


def wave_env(tmp_path, implementme=NO_QUESTIONS, shipit=":", head_pr="", script=None):
    """The command and environment of one wave. The fake claude runs `implementme` or `shipit` (shell text) in the worktree.
    In them, $n is the number of the item. `head_pr`: shell text that prints the PR of a branch (`gh pr list --head`)."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    log = tmp_path / "claude.log"
    fakes = {
        "gh": f'case "$*" in "repo view"*) echo me/app;; *"--head "*) {head_pr or ":"};; *) echo "[]";; esac',
        "claude": f'echo "$PWD $*" >> "{log}"\nn=${{PWD##*T-}}\ncase "$*" in\n*/irs:implementme*) git checkout -q -b "t-$n-x" 2>/dev/null\n{implementme};;\n*) {shipit};;\nesac\necho "{{}}"',
        "osascript": ":",
        "caffeinate": ":",
    }
    for name, body in fakes.items():
        (bin_dir / name).write_text(f"#!/bin/sh\n{body}\n")
        (bin_dir / name).chmod(0o755)
    script = script or Path(__file__).resolve().parents[1] / "skills" / "shipit" / "wave.py"
    names = {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in (("NAME", "t"), ("EMAIL", "t@t"))}
    return [sys.executable, str(script)], {**os.environ, **names, "PATH": f"{bin_dir}:{os.environ['PATH']}", "HOME": str(tmp_path)}


def wave(tmp_path, **fakes):
    """Run one wave in `app`. Return ({item: state}, the full output, the calls of claude)."""
    command, env = wave_env(tmp_path, **fakes)
    log = tmp_path / "claude.log"
    log.write_text("")
    r = subprocess.run(command, cwd=tmp_path / "app", env=env, capture_output=True, text=True)
    assert not r.stderr, r.stderr
    out = json.loads(r.stdout)
    return {i["item"]: i["state"] for i in out.get("items", [])}, out, log.read_text().splitlines()


def test_a_wave_builds_each_item_and_reports_its_pr(tmp_path):
    sandbox(tmp_path, TWO)
    states, _, calls = wave(tmp_path, implementme='printf "## Files\\n- touch: \\`src/$n.py\\`\\n## Questions\\n- none\\n" > IMPLEMENTME.md', head_pr="echo https://x/pull/1")
    assert states == {"T-1": "PR, no CI", "T-2": "PR, no CI"} and len(calls) == 4
    assert not (tmp_path / "app-worktrees" / "T-1").exists()


def test_a_build_that_ended_with_commits_and_no_report_is_kept(tmp_path):
    app = sandbox(tmp_path, ONE)
    # Build step 7 removes IMPLEMENTME.md and commits. Then the session ends before the push (closed laptop, usage limit).
    ended = "echo x > a.py && git add a.py && git commit -q -m 'T-1: work' && rm IMPLEMENTME.md"
    assert wave(tmp_path, shipit=ended)[0] == {"T-1": "no PR"}
    built = git(app, "rev-parse", "t-1-x")
    states, out, calls = wave(tmp_path)
    assert git(app, "rev-parse", "t-1-x") == built  # the next wave does not delete the commits
    assert states == {"T-1": "not clean"} and not calls
    assert "no report.md" in out["items"][0]["detail"]


def test_a_folder_with_no_work_and_no_implementme_starts_again(tmp_path):
    sandbox(tmp_path, ONE)
    assert wave(tmp_path, implementme=":")[0] == {"T-1": "failed"}
    git(tmp_path / "app", "worktree", "add", "-q", "-b", "t-1-x", str(tmp_path / "app-worktrees" / "T-1"), "main")  # a wave that was killed
    assert wave(tmp_path, implementme=QUESTION)[0] == {"T-1": "needs you"}


def test_an_item_with_the_answers_of_the_owner_builds_at_once_from_its_draft(tmp_path):
    sandbox(tmp_path, TWO)
    draft = tmp_path / "app-worktrees" / "T-2" / "IMPLEMENTME.md"
    # T-1 fails (usage limit). T-2 has a question.
    assert wave(tmp_path, implementme='[ "$n" = 1 ] || ' + QUESTION)[0] == {"T-1": "failed", "T-2": "needs you"}
    draft.write_text("## Files\n- touch: `src/a.py`\n## Decisions\n- the owner chose B\n## Questions\n- none\n")  # the owner answers
    states, out, _ = wave(tmp_path, head_pr='case "$*" in *t-1-x*) echo https://x/pull/1;; esac')
    # T-2 does not wait for the planning of T-1. Its fake build opens no PR, so T-1 is free. test_wave_loop.py has the held items.
    assert states == {"T-1": "PR, no CI", "T-2": "no PR"}
    assert "the owner chose B" in draft.read_text()


def test_a_folder_with_no_branch_does_not_get_the_pr_of_another_item(tmp_path):
    sandbox(tmp_path, ONE)
    # A rebase that stopped, or `git checkout <sha>`: the folder has no current branch. `gh pr list --head ""` lists every open PR.
    no_branch = "echo x > a.py && git add a.py && git commit -q -m work && git checkout -q --detach"
    other_pr = 'case "$*" in *"--head  --json"*) echo https://x/pull/99;; esac'
    states, out, _ = wave(tmp_path, shipit=no_branch, head_pr=other_pr)
    assert states == {"T-1": "no PR"}, out
    assert (tmp_path / "app-worktrees" / "T-1" / "a.py").exists()


def test_a_folder_that_is_gone_after_the_build_does_not_stop_the_summary(tmp_path):
    sandbox(tmp_path, ONE)
    states, _, _ = wave(tmp_path, shipit='git worktree remove --force "$PWD"')
    assert states == {"T-1": "no PR"}


def test_a_second_wave_in_the_same_repo_stops(tmp_path):
    sandbox(tmp_path, ONE)
    log = tmp_path / "claude.log"
    command, env = wave_env(tmp_path, implementme="sleep 3; " + QUESTION)
    first = subprocess.Popen(command, cwd=tmp_path / "app", env=env, stdout=subprocess.PIPE, text=True)
    while not (log.exists() and log.read_text()):  # the first wave started its session
        time.sleep(0.1)
    second = subprocess.run(command, cwd=tmp_path / "app", env=env, capture_output=True, text=True)
    assert "already runs" in json.loads(second.stdout).get("stop", ""), second.stdout
    assert [i["state"] for i in json.loads(first.communicate()[0])["items"]] == ["needs you"]
    assert len(log.read_text().splitlines()) == 1
    assert wave(tmp_path)[0] == {"T-1": "needs you"}  # the first wave ended, so the next one runs


def test_a_killed_wave_blocks_the_next_one_while_its_session_runs(tmp_path):
    sandbox(tmp_path, ONE)
    log = tmp_path / "claude.log"
    command, env = wave_env(tmp_path, implementme="sleep 3; " + QUESTION)
    first = subprocess.Popen(command, cwd=tmp_path / "app", env=env, stdout=subprocess.PIPE, text=True)
    while not (log.exists() and log.read_text()):
        time.sleep(0.1)
    first.send_signal(signal.SIGTERM)  # the owner closed the session that started the wave
    first.wait()
    second = subprocess.run(command, cwd=tmp_path / "app", env=env, capture_output=True, text=True)
    assert "already runs" in json.loads(second.stdout).get("stop", ""), second.stdout
    time.sleep(3.5)  # the session of the killed wave ends
    assert wave(tmp_path)[0] == {"T-1": "needs you"}


def test_a_worktree_folder_that_the_owner_deleted_does_not_stop_the_wave(tmp_path):
    import shutil
    sandbox(tmp_path, ONE)
    assert wave(tmp_path, implementme=QUESTION)[0] == {"T-1": "needs you"}
    shutil.rmtree(tmp_path / "app-worktrees" / "T-1")  # git still has the worktree in its list
    states, out, _ = wave(tmp_path, implementme='[ "$(git branch --show-current)" = t-1-x ] && ' + QUESTION)  # the branch name is free again
    assert states == {"T-1": "needs you"}, out


def test_the_report_of_another_plan_with_the_same_item_number_does_not_stop_an_item(tmp_path):
    sandbox(tmp_path, "### Chunk 1: A | status: ready\n- [ ] T-1: Shared (repo: other) (after: none)\n")
    record = tmp_path / "other" / ".git" / "shipit" / "T-1"  # T-1 of another app was built in `other` before
    record.mkdir(parents=True)
    (record / "report.md").write_text("| result | clean after round 1 |\n| PR | #5 |\n")
    assert wave(tmp_path, implementme=QUESTION)[0] == {"T-1": "needs you"}
    (tmp_path / "other-worktrees" / "app-T-1" / "IMPLEMENTME.md").write_text("## Files\n- touch: `src/a.py`\n## Questions\n- none\n")  # the owner answers
    states, out, calls = wave(tmp_path)
    assert states == {"T-1": "no PR"} and "/irs:shipit wave-item" in calls[0], out
    assert list(record.parent.glob("T-1.old-*/report.md"))  # the old record is kept


def test_the_lock_file_of_an_ended_wave_does_not_stop_a_wave(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(wave_lock, "LOCK", None)
    path = wave_lock.lock_path("me/app")
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"pid": os.getpid(), "folder": "/old"}))  # a wave that crashed: its process id is in use again
    wave_lock.one_wave("me/app", tmp_path, tmp_path / "wave.log", tmp_path / "wave-stop")
    try:
        assert json.loads(path.read_text())["folder"] == str(tmp_path)
    finally:
        wave_lock.LOCK.close()
        monkeypatch.setattr(wave_lock, "LOCK", None)


def test_a_wave_in_a_second_clone_of_the_same_repo_stops(tmp_path):
    sandbox(tmp_path, ONE)
    git(tmp_path, "clone", "-q", "app.git", "clone")
    log = tmp_path / "claude.log"
    command, env = wave_env(tmp_path, implementme="sleep 3; " + QUESTION)
    first = subprocess.Popen(command, cwd=tmp_path / "app", env=env, stdout=subprocess.PIPE, text=True)
    while not (log.exists() and log.read_text()):
        time.sleep(0.1)
    second = subprocess.run(command, cwd=tmp_path / "clone", env=env, capture_output=True, text=True)
    stop = json.loads(second.stdout).get("stop", "")
    assert "A wave already runs for me/app" in stop and str(tmp_path / "app") in stop and "wave-stop" in stop, second.stdout
    first.communicate()


def test_two_waves_that_start_at_the_same_moment_do_not_both_run(tmp_path):
    sandbox(tmp_path, ONE)
    command, env = wave_env(tmp_path, implementme="sleep 2; " + QUESTION)
    procs = [subprocess.Popen(command, cwd=tmp_path / "app", env=env, stdout=subprocess.PIPE, text=True) for _ in range(3)]
    outs = [json.loads(p.communicate()[0]) for p in procs]
    assert sum("stop" in o for o in outs) == 2, outs


def test_waves_of_two_repos_run_at_the_same_time(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(wave_lock, "LOCK", None)
    wave_lock.one_wave("me/app", tmp_path, tmp_path / "wave.log", tmp_path / "wave-stop")
    first = wave_lock.LOCK
    try:
        monkeypatch.setattr(wave_lock, "LOCK", None)
        wave_lock.one_wave("me/other", tmp_path, tmp_path / "wave.log", tmp_path / "wave-stop")
        wave_lock.LOCK.close()
        monkeypatch.setattr(wave_lock, "LOCK", None)
        with pytest.raises(Stop, match="already runs for Me/App"):
            wave_lock.one_wave("Me/App", tmp_path, tmp_path / "wave.log", tmp_path / "wave-stop")
    finally:
        first.close()


def test_the_prs_of_a_wave_wait_for_their_checks_at_the_same_time(tmp_path, monkeypatch, capsys):
    import failure_report as reports
    import wave as wave_py
    app = sandbox(tmp_path, TWO)
    plan = 'printf "## Files\\n- touch: \\`src/$n.py\\`\\n## Questions\\n- none\\n" > IMPLEMENTME.md'
    _, env = wave_env(tmp_path, implementme=plan, head_pr="echo https://x/pull/1")
    for name in ("PATH", "HOME", "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
        monkeypatch.setenv(name, env[name])
    monkeypatch.chdir(app)
    monkeypatch.setattr(reports, "ADD_REPORT", add_report(tmp_path, f'echo "$2" >> "{tmp_path}/saved.txt"'))  # never the real script of the owner
    both = threading.Barrier(2)  # it opens only when the two waits run together

    def never_reports(pr, cwd=None, timeout=0):  # the PR has no check at the end of its wait
        both.wait(timeout=20)
        return "pending", []

    monkeypatch.setattr(wave_py, "wait_checks", never_reports)
    wave_py.main()
    assert [i["state"] for i in json.loads(capsys.readouterr().out)["items"]] == ["PR, CI not done"] * 2
    assert len((tmp_path / "saved.txt").read_text().splitlines()) == 2  # both failure reports went to the fake script


def test_a_branch_with_a_name_like_a_plan_branch_does_not_stop_the_wave(tmp_path):
    app = sandbox(tmp_path, ONE)
    git(app, "branch", "plan-chunk-1-backup")
    assert wave(tmp_path, implementme=QUESTION)[0] == {"T-1": "needs you"}
    assert "plan-chunk-1-backup" in git(app, "branch")


def test_an_item_checked_with_a_capital_x_is_done():
    assert wave_of("### Chunk 1: A | status: ready\n- [X] T-1: a\n\n- [ ] T-2: b (after: T-1)\n")[:2] == (["T-2"], [])


def test_a_ready_chunk_with_no_item_needs_no_chunk_report():
    assert wave_of("### Chunk 1: A | status: ready\n* [ ] T-1: a\n")[2] == []


def test_a_plan_branch_with_no_pr_gives_the_command_for_its_pr(tmp_path):
    app = sandbox(tmp_path, ONE.replace("ready", "draft"))
    git(app, "checkout", "-q", "-b", "plan-chunk-1")
    (app / "plan.md").write_text(ONE)
    git(app, "commit", "-q", "-am", "Plan: chunk 1 ready")
    states, out, calls = wave(tmp_path)
    assert states == {"chunk 1": "no plan PR"} and "gh pr create --head plan-chunk-1" in out["items"][0]["detail"] and not calls


def test_a_wave_does_not_change_the_work_of_the_owner_in_the_main_folder(tmp_path):
    app = sandbox(tmp_path, ONE)
    git(app, "checkout", "-q", "-b", "my-work")
    (app / "plan.md").write_text("a plan session changes this file\n")  # it is not committed
    states, _, _ = wave(tmp_path, implementme=QUESTION)
    assert states == {"T-1": "needs you"}  # the item starts from origin/main
    assert (app / "plan.md").read_text() == "a plan session changes this file\n" and git(app, "branch", "--show-current").strip() == "my-work"
    assert git(tmp_path / "app-worktrees" / "T-1", "show", "HEAD:plan.md") == ONE
