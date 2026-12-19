"""Failures around the loop of skills/shipit/wave.py. Run: uv run --with pytest --with pyyaml pytest -q tests/test_wave_loop_gaps.py

Each test in the part "Defects" failed on shipit 1.38.0 (commit 3cecca6).
Each test in the part "Cases that work" passes. It covers a case that test_wave_loop.py does not have.
The tests use the fake `claude`, `gh` and `osascript` of test_wave_loop.py. No test calls add-report.sh: HOME is a temporary folder.
"""
import fcntl
import json
import os
import signal
import subprocess
import sys
import time

import pytest

from test_wave_loop import SHIPIT, World, code, critical_list, git, states, world  # noqa: F401  (world is a fixture)

sys.path.insert(0, str(SHIPIT))
from wave import find_wave, parse_plan  # noqa: E402

LAST_LINE = 'print(json.dumps({"result": "done", "total_cost_usd": 1}))'


def patch(w, name, old, new):
    """Change one fake program of this test."""
    path = w.tmp / "bin" / name
    assert old in path.read_text()
    path.write_text(path.read_text().replace(old, new))


def session_output(w):
    """cfg `stdout`: what the fake session prints. cfg `exit`: its exit code."""
    patch(w, "claude", LAST_LINE, 'print(cfg.get("stdout") or json.dumps({"result": "done", "total_cost_usd": 1}))\nsys.exit(cfg.get("exit", 0))')


def start(w, more=""):
    """As World.start, with more settings of wave.py. A setting that wave.py does not have changes nothing."""
    text = (f"import json, sys; sys.path.insert(0, {str(SHIPIT)!r}); import wave; wave.POLL = 0.2; wave.RUN_TIMEOUT = 3; {more}\n"
            "try:\n    wave.main()\nexcept wave.Stop as e:\n    print(json.dumps({'stop': str(e)})); sys.exit(1)\n")
    env = {**os.environ, "PATH": f"{w.tmp / 'bin'}:{os.environ['PATH']}", "HOME": str(w.tmp), "FAKE": str(w.tmp),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    w.proc = subprocess.Popen([sys.executable, "-c", text], cwd=w.app, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return w.proc


def stop_all(w):
    """Stop the wave and each session that it started. The test started them all."""
    path = w.app / ".git" / "shipit" / "wave.pid"
    pids = path.read_text().split() if path.exists() else []
    w.proc.kill()
    for pid in pids:
        try:
            os.kill(int(pid), signal.SIGKILL)
        except (OSError, ValueError):
            pass


def alive(w):
    """Fail with the error of wave.py when it ended."""
    assert w.proc.poll() is None, f"wave.py ended: {w.proc.stderr.read()[-400:]}"
    return True


# ---------------------------------------------------------------- Defects


def test_a_session_that_prints_json_that_is_not_an_object_does_not_end_the_run(world):
    """F-1. claude() reads `reply.get` on a list. The error goes through the future to the main loop. The run ends with a traceback."""
    w = world(["T-1: a (after: none)", "T-2: b (after: none)"], {"T-1": {"stdout": "[]"}, "T-2": {"plan": 1.0}})
    session_output(w)
    w.start()
    w.until(lambda: w.pr_open("T-2") or w.proc.poll() is not None)
    assert alive(w) and w.pr_open("T-2")  # the other item continues, and the run still waits for its merge


def test_a_session_that_never_ends_is_stopped_and_the_owner_is_told(world):
    """F-2. claude() waits for the session with no time limit. The log shows only `started`. The run cannot end."""
    w = world(["T-1: a (after: none)"], {"T-1": {"build": 60}})
    start(w, "wave.SESSION_TIMEOUT = 2")
    try:
        w.until(lambda: w.count("build", "T-1"))
        time.sleep(6)
        lines = [x for x in w.log().splitlines() if " T-1: " in x and " T-1: started: " not in x]
        assert lines, f"6 s after the limit, the log says nothing about the session that hangs: {w.log()}"
    finally:
        stop_all(w)


def test_a_merge_that_fails_one_time_is_tried_again(world):
    """F-3. care() keeps the result of a failed `gh pr merge` for the same head and main. It never tries again."""
    w = world(["T-1: a (after: none)"], {"T-1": code("n1")})
    critical_list(w)
    patch(w, "gh", 'if a[:2] == ["pr", "merge"]:  # a squash merge, as on GitHub\n',
          'if a[:2] == ["pr", "merge"]:  # a squash merge, as on GitHub\n    if (tmp / "merge-fails").exists():\n        (tmp / "merge-fails").unlink()\n        sys.exit("HTTP 502")\n')
    (w.tmp / "merge-fails").touch()
    w.start()
    w.until(lambda: w.gh("pr", "merge"))
    w.until(lambda: w.main("src/n1.py"), 8)  # the second try merges it
    assert states(w.end()) == {"T-1": "merged"}


@pytest.mark.parametrize("first", [{"mergeStateStatus": "BLOCKED"}, {"labels": [{"name": "owner-review"}]}])
def test_a_no_that_can_change_is_asked_again(world, first):
    """F-4. care() keeps a "you review it" for the same head and main. A rule of GitHub that
    is met later, or a label that the owner removes, changes neither. A failed check keeps the PR for the owner: that is on purpose."""
    w = world(["T-1: a (after: none)"], {"T-1": code("n1")})
    critical_list(w)
    (w.tmp / "gh.json").write_text(json.dumps(first))
    w.start()
    w.until(lambda: "you review it" in w.log())
    (w.tmp / "gh.json").unlink()  # GitHub now says CLEAN and SUCCESS for the same commit
    w.until(lambda: w.gh("pr", "merge"), 8)
    assert states(w.end()) == {"T-1": "merged"}


def test_a_plan_of_a_session_that_failed_is_not_built(world):
    """F-5. end_job() does not read the `ok` value of the planning session. A file from a session that ended with an error is built."""
    w = world(["T-1: a (after: none)"], {"T-1": {"stdout": json.dumps({"result": "API Error: 529", "is_error": True}), "exit": 1}})
    session_output(w)
    w.start()
    try:
        w.until(lambda: w.count("plan", "T-1", "end"))
        time.sleep(1.5)
        assert not w.count("build", "T-1")  # no paid build session on a plan that can be half made
    finally:
        stop_all(w)


def test_a_merged_pr_that_did_not_check_its_item_is_told_to_the_owner(world):
    """F-6. The loop reads only the open PRs. A PR that is not open and whose item is not checked counts as closed.
    The next start then plans and builds an item whose code is on main."""
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    # A corrected loop must ask GitHub. The fake then answers MERGED for a PR in merged.json.
    patch(w, "gh", 'if a[:2] == ["pr", "view"]:\n', 'merged = json.loads((tmp / "merged.json").read_text()) if (tmp / "merged.json").exists() else []\n'
          'if a[:2] == ["pr", "view"] and int(a[2]) in merged:\n    print(json.dumps({"number": int(a[2]), "state": "MERGED", "mergedAt": "2026-01-01T00:00:00Z"}))\n    sys.exit()\n'
          'if a[:2] == ["pr", "list"] and ("merged" in a or "all" in a):\n    print(json.dumps([{"number": n, "state": "MERGED", "headRefName": f"t-{n}-x", "mergedAt": "2026-01-01T00:00:00Z"} for n in merged]))\n    sys.exit()\n'
          'if a[:2] == ["pr", "view"]:\n')
    w.start()
    w.until(lambda: "T-1: PR, no CI" in w.log())
    git(w.owner, "pull", "-q")  # the owner merges the PR on GitHub. The PR did not check T-1 in plan.md
    (w.owner / "src" / "a.py").write_text("T-1\n")
    git(w.owner, "commit", "-q", "-am", "T-1: a (#1)")
    git(w.owner, "push", "-q")
    (w.tmp / "merged.json").write_text("[1]")
    with (w.tmp / "prs.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        (w.tmp / "prs.new").write_text("[]")
        (w.tmp / "prs.new").replace(w.tmp / "prs.json")
    assert states(w.end()) == {"T-1": "not checked"}


@pytest.mark.parametrize("lines", [["T-1: a (after: T-2)", "T-2: b (after: T-1)"], ["T-1: a (after: T-1)"]])
def test_items_that_wait_for_each_other_are_told_to_the_owner(lines):
    """F-7. find_wave() skips an item whose `after:` item is not done. In a circle no item can ever start, and no line says it."""
    plan = "### Chunk 1: Example | status: ready\n" + "".join(f"- [ ] {x}\n\n" for x in lines)
    wave, notes, _, _ = find_wave(parse_plan(plan))
    assert not wave and {n["item"] for n in notes} == {x.split(":")[0] for x in lines}


@pytest.mark.skipif(sys.platform != "darwin", reason="a macOS notification")
def test_a_notification_that_hangs_does_not_stop_the_loop(world):
    """F-8. notify() starts osascript with no time limit, in the thread of the loop."""
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    (w.tmp / "bin" / "osascript").write_text("#!/bin/sh\nexec sleep 60\n")
    w.start()
    w.until(lambda: w.pr_open("T-1"))
    time.sleep(0.5)
    w.merge("T-1")
    out, _ = w.proc.communicate(timeout=25)  # TimeoutExpired: the loop waits for osascript
    assert states(json.loads(out)) == {"T-1": "merged"}


def test_an_open_pr_of_an_earlier_run_is_in_the_summary_after_its_merge(world):
    w = world(["T-1: a (after: none)"], {"T-1": {}})
    first = w.start()
    w.until(lambda: "T-1: PR, no CI" in w.log())
    first.kill()
    first.wait()
    w.start()
    w.until(lambda: "T-1: PR open" in w.log())
    w.merge("T-1")
    assert states(w.end()) == {"T-1": "merged"}


def test_an_error_in_each_look_ends_the_run_and_tells_the_owner(world):
    w = world(["T-1: a (after: none)"], {"T-1": {"questions": "which colour?", "plan": 0.5}, "T-2": {}})
    w.start()
    w.until(lambda: w.count("plan", "T-1"))
    path = w.tmp / "app-worktrees" / "T-1" / "IMPLEMENTME.md"
    w.until(lambda: path.exists())
    path.write_bytes(b"\xff")  # not UTF-8: each look fails
    w.proc.wait(timeout=20)
    assert w.proc.returncode and "wave: paused" in w.log() and "wave: failed: shipit stopped: UnicodeDecodeError" in w.log()


# ---------------------------------------------------------------- Cases that work


def test_an_answer_in_the_same_run_starts_the_build_with_the_same_plan(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: none)"], {"T-1": {"questions": "which colour?"}, "T-2": {}})
    w.start()
    w.until(lambda: "T-1: needs you" in w.log() and w.pr_open("T-2"))
    path = w.tmp / "app-worktrees" / "T-1" / "IMPLEMENTME.md"
    path.write_text(path.read_text().replace("- which colour?", "- none"))  # as /irs:implementme does after the answers
    w.until(lambda: w.pr_open("T-1"))
    w.merge("T-1")
    w.merge("T-2")
    assert states(w.end()) == {"T-1": "merged", "T-2": "merged"} and w.count("plan", "T-1") == 1


def test_an_answer_after_the_end_of_the_run_builds_at_the_next_start(world):
    w = world(["T-1: a (after: none)"], {"T-1": {"questions": "which colour?"}})
    w.start()
    assert states(w.end()) == {"T-1": "needs you"}  # nothing else is open, so the run ends
    path = w.tmp / "app-worktrees" / "T-1" / "IMPLEMENTME.md"
    path.write_text(path.read_text().replace("- which colour?", "- none"))
    w.start()
    w.until(lambda: w.pr_open("T-1"))
    w.merge("T-1")
    assert states(w.end()) == {"T-1": "merged"} and w.count("plan", "T-1") == 1


def test_a_plan_that_changes_during_the_run_is_read_again(world):
    w = world(["T-1: a (after: none)"], {"T-1": {"build": 1.5}, "T-2": {}})
    w.start()
    w.until(lambda: w.count("build", "T-1"))
    git(w.owner, "pull", "-q")  # the owner removes the item that builds now, and adds a new one
    (w.owner / "plan.md").write_text("### Chunk 1: Example | status: ready\n- [ ] T-2: b (after: none)\n")
    git(w.owner, "commit", "-q", "-am", "plan")
    git(w.owner, "push", "-q")
    w.until(lambda: w.pr_open("T-2") and w.pr_open("T-1"))
    assert alive(w)
    w.merge("T-2")
    out = states(w.end())  # T-1 is not in the plan, so the run does not wait for its PR
    assert out == {"T-1": "PR, no CI", "T-2": "merged"}


def test_a_kill_in_the_planning_session_plans_the_item_one_more_time_only(world):
    w = world(["T-1: a (after: none)"], {"T-1": {"plan": 1.0}})
    first = w.start()
    w.until(lambda: w.count("plan", "T-1"))
    pids = (w.app / ".git" / "shipit" / "wave.pid").read_text().split()
    first.kill()
    first.wait()
    for pid in pids[1:]:  # the session dies too, as at a restart of the Mac
        os.kill(int(pid), signal.SIGKILL)
    time.sleep(0.3)
    w.start()
    w.until(lambda: w.pr_open("T-1"))
    w.merge("T-1")
    assert states(w.end()) == {"T-1": "merged"}
    assert w.count("plan", "T-1") == 2 and w.count("build", "T-1") == 1


def test_gh_that_fails_for_some_looks_pauses_the_run_and_it_continues(world):
    w = world(["T-1: a (after: none)", "T-2: b (after: T-1)"], {"T-1": {}, "T-2": {}})
    patch(w, "gh", "a, prs = sys.argv[1:]", 'if (tmp / "no-network").exists() and sys.argv[1:3] == ["pr", "list"] and "--head" not in sys.argv:\n    sys.exit("API rate limit exceeded")\na, prs = sys.argv[1:]')
    w.start()
    w.until(lambda: w.pr_open("T-1"))
    (w.tmp / "no-network").touch()
    w.until(lambda: "wave: paused" in w.log() and "rate limit" in w.log())
    w.merge("T-1")
    time.sleep(0.6)
    assert alive(w) and not w.count("plan", "T-2")
    (w.tmp / "no-network").unlink()
    w.until(lambda: w.pr_open("T-2"))
    w.merge("T-2")
    assert states(w.end()) == {"T-1": "merged", "T-2": "merged"}
    if sys.platform == "darwin":
        assert (w.tmp / "notify.log").read_text().count("wave: paused") == 1
