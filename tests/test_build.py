"""Free tests for skills/shipit/build.py, with a fake `claude` and `gh`. Run: uv run --with pytest pytest tests/test_build.py

There is at least one test for each end of a build: pr, not clean, andon, failing, failed, paused, and a build that does not start.
"""
import json
import re
import signal
import sys
import time
from pathlib import Path

import pytest

from build_world import BUG, CLEAN, CODE, DOCS, IMPLEMENTME, PLAN, PROOF, SHORT, SHIPIT, World, found

sys.path.insert(0, str(SHIPIT))
import providers  # noqa: E402
from contracts import MODES, rules_text  # noqa: E402
from implementme_md import warnings  # noqa: E402
from run_record import corrected  # noqa: E402


@pytest.fixture
def world(tmp_path):
    return lambda cfg, **more: World(tmp_path, cfg, **more)


def fix(n, **files):
    return {"files": files or {"src/a.py": f"{n}\n"}, "answer": {"status": "done", "fixed": ["F-1"]}}


# ---------------------------------------------------------------- pr


def test_a_clean_build_opens_one_pr(world):
    w = world({"impl-1": CODE, "review-1": CLEAN})
    r = w.build("--tick", "T-2=homelab#12")
    assert (r["state"], r["result"], r["pr"], r["checks"]) == ("pr", "clean after round 1", "20", "checks: pass"), w.out
    assert w.labels() == ["impl-1", "review-1"] and r["usd"] == 2.25  # with the security review
    pr = w.pr()
    assert pr["title"] == "T-1: Add x" and [x for x in pr["body"].splitlines() if x.startswith("## ")] == ["## Summary", "## Proof: a real run", "## Before you merge"]
    assert "The app now has x." in pr["body"] and "$ python3 src/a.py\nx\n" in pr["body"] and "Closes #7" in pr["body"] and "Done when" not in pr["body"]
    assert "### Done when 1: c" in (w.R / "proof-check.md").read_text()
    remote = w.git("rev-parse", "t-1-x", cwd=w.tmp / "app.git")
    assert remote == w.git("rev-parse", "HEAD")
    plan = w.git("show", "HEAD:plan.md")
    assert "- [x] T-1:" in plan and "- [x] T-2:" in plan and plan.count(" (pr: homelab#12)") == 1 and "status: done" in plan
    assert not (w.app / "IMPLEMENTME.md").exists() and not w.git("status", "--porcelain")
    assert "issue: #7" in (w.R / "IMPLEMENTME.md").read_text()


def test_each_agent_gets_only_its_tools_and_its_inputs(world):
    w = world({"impl-1": CODE, "review-1": found(BUG), "impl-2": fix(2), "review-2": CLEAN})
    assert w.build()["result"] == "clean after round 2"
    calls = w.calls()
    for call, mode in zip(calls, ("implementer-build", "reviewer-round1", "implementer-fix", "reviewer-later"), strict=True):
        a, c = call["args"], MODES[mode]
        option = lambda name: a[a.index(name) + 1]  # noqa: E731
        assert call["role"] == c["role"] and option("--tools") == "Read,Bash" and option("--model") == providers.model(c["level"], "claude") and option("--max-budget-usd") == str(c["budget_usd"])
        assert Path(option("--system-prompt-file")).read_text() == rules_text(mode) and "**/CLAUDE.md" in option("--settings") and "--agent" not in a
    build, review, fixing, second = (c["prompt"] for c in calls)
    fix_base = json.loads((w.R / "state.json").read_text())["agents"]["impl-2"]["before"]
    assert "It adds x." in build and "<findings>" not in build
    assert f"base: {w.start}\n" in review and "- src/a.py" in review and "- `true`: pass" in review and "It adds x." in review
    assert "x is | wrong" in fixing and "I ran a." not in fixing  # the findings, and nothing else of the review
    assert "<prior findings>" in second and "<implementer result>" in second and f"fix base: {fix_base}\n" in second


def test_round_3_can_end_clean(world):
    w = world({"impl-1": CODE, "review-1": found(BUG), "impl-2": fix(2), "review-2": found(BUG), "impl-3": fix(3), "review-3": CLEAN})
    assert w.build()["result"] == "clean after round 3" and w.pr()


def test_a_text_fix_needs_no_second_review(world):
    w = world({"impl-1": CODE, "review-1": found(DOCS, proof=[PROOF], **SHORT), "impl-2": fix(2, **{"README.md": "right\n"})})
    r = w.build()
    assert r["result"] == "clean after round 1 (text fix)" and w.labels() == ["impl-1", "review-1", "impl-2"]
    assert "I ran a." in w.pr()["body"]  # the proof of review 1


@pytest.mark.parametrize("review, change", [
    ({**DOCS, "type": "bug"}, {"README.md": "right\n"}),
    ({k: v for k, v in DOCS.items() if k != "type"}, {"README.md": "right\n"}),
    ({**DOCS, "where": "src/a.py:3"}, {"README.md": "right\n"}),
    ({**DOCS, "where": "docs/adr/0001-x.md:3"}, {"README.md": "right\n"}),
    (DOCS, {"README.md": "right\n", "src/a.py": "y\n"}),
    (DOCS, {"docs/adr/0001-x.md": "y\n"}),
    (DOCS, {"docs/decisions.md": "y\n"}),
    (DOCS, {"docs/hosting.md": "y\n"}),
    (DOCS, {"docs/outside-systems.md": "y\n"}),
])
def test_each_doubt_about_a_text_fix_gives_a_second_review(world, review, change):
    w = world({"impl-1": CODE, "review-1": found(review, proof=[PROOF], **SHORT), "impl-2": fix(2, **change), "review-2": CLEAN})
    assert w.build()["result"] == "clean after round 2" and w.labels()[-1] == "review-2"


def test_a_disputed_docs_finding_gives_a_second_review(world):
    w = world({"impl-1": CODE, "review-1": found(DOCS, proof=[PROOF], **SHORT), "impl-2": {"files": {"README.md": "right\n"}, "answer": {"status": "done", "disputed": [{"finding": "F-1", "evidence": "e"}]}}, "review-2": CLEAN})
    assert w.build()["result"] == "clean after round 2"


def test_open_gaps_go_back_to_the_implementer_one_time(world):
    w = world({"impl-1": {**CODE, "answer": {"status": "done", "gaps": ["no test for y"]}}, "impl-1b": fix(2), "review-1": CLEAN})
    assert w.build()["state"] == "pr" and w.labels() == ["impl-1", "impl-1b", "review-1"]
    assert json.loads((w.R / "findings-impl-1.json").read_text())["findings"] == [{"id": "G-1", "problem": "no test for y"}]


def test_changes_that_are_not_committed_go_back(world):
    w = world({"impl-1": {**CODE, "dirty": {"README.md": "not committed\n"}}, "impl-1b": fix(2, **{"README.md": "now\n"}), "review-1": CLEAN})
    assert w.build()["state"] == "pr" and "README.md" in (w.R / "findings-impl-1.json").read_text()


def test_security_notes_are_never_in_the_pr(world):
    notes = ["src/b.py:4: old code", {"text": "src/c.py:9: an open door", "security": True}]
    w = world({"impl-1": {**CODE, "answer": {**CODE["answer"], "notes": notes}}, "review-1": CLEAN})
    r = w.build()
    assert r["security_notes"] == ["src/c.py:9: an open door"]
    assert "SECURITY" in w.out and "open door" in w.out and "old code" in w.out
    report = (w.R / "report.md").read_text()
    assert "open door" in report and "old code" in report
    assert "door" not in w.pr()["body"] and "old code" not in w.pr()["body"]


def test_a_missing_proof_is_asked_for_one_time(world):
    w = world({"impl-1": CODE, "review-1": {"answer": {"verdict": "clean"}, "resumed": CLEAN["answer"]}})
    assert w.build()["state"] == "pr" and w.labels() == ["impl-1", "review-1", "review-1+"] and "I ran a." in w.pr()["body"]


def test_a_proof_that_stays_missing_is_said_in_the_pr(world):
    w = world({"impl-1": CODE, "review-1": {"answer": {"verdict": "clean"}, "resumed": None}})
    assert w.build()["state"] == "pr" and "## Proof: no real run\nNo real run: the reviewer gave no reason." in w.pr()["body"]


def test_a_docs_pr_needs_no_proof(world):
    w = world({"impl-1": {**CODE, "files": {"README.md": "new\n"}}, "review-1": {"answer": {"verdict": "clean"}}})
    assert w.build()["state"] == "pr" and "Only documentation changed" in w.pr()["body"] and w.labels() == ["impl-1", "review-1"]


@pytest.mark.parametrize("upload", [True, False])
def test_screenshots_go_to_the_pr_and_the_files_stay_in_the_run_folder(world, upload):
    w = world({"impl-1": CODE, "review-1": {"answer": {"verdict": "clean", "proof": [{**PROOF, "screenshot": "$R/proof-1.png"}]}, "sleep": 1}})
    w.gh(fail=[] if upload else [["--attach"]])
    p = w.start_build()
    while not (w.tmp / "at-review-1").exists():
        time.sleep(0.05)
    (w.R / "proof-1.png").write_text("png")
    out, err = p.communicate(timeout=30)
    assert not err and w.pr(), out
    assert ("](./proof-1.png)" in w.pr()["body"]) is upload and ("Screenshot not uploaded" in w.pr()["body"]) is not upload
    assert (w.R / "proof-1.png").exists() and (w.R / "proof-check.md").exists() and len(w.gh()["prs"]) == 1


def test_a_plan_in_another_repo_is_named_in_the_pr_and_no_plan_file_changes(world):
    w = world({"impl-1": CODE, "review-1": CLEAN})
    (w.app / "IMPLEMENTME.md").write_text(IMPLEMENTME.replace("issue: none", "issue: none\nplan: me/other"))
    assert w.build()["state"] == "pr"
    assert "plan.md is in me/other. The next /irs:shipit wave there checks T-1." in w.pr()["body"] and w.git("show", "HEAD:plan.md") == PLAN.strip()


@pytest.mark.parametrize("args, flags, there", [([], ["irs-learn"], True), (["--wave"], ["irs-learn"], False), (["--wave"], ["irs-learn", "irs-approve-plans"], True), ([], [], False)])
def test_the_learn_section_is_only_for_an_owner_who_reads_it(world, args, flags, there):
    w = world({"impl-1": CODE, "review-1": CLEAN})
    for f in flags:
        (w.app / ".git" / f).touch()
    w.build(*args)
    assert ("## Learn" in w.pr()["body"]) is there and ("learn" in w.labels()) is there


def test_a_learn_writer_that_changes_the_repo_gives_no_pr(world):
    w = world({"impl-1": CODE, "review-1": CLEAN, "learn": {"files": {"src/z.py": "nobody reviewed it\n"}}})
    (w.app / ".git" / "irs-learn").touch()
    r = w.build()
    assert r["state"] == "not clean" and "the Learn writer changed the repo" in r["reason"] and nothing_published(w)


def test_a_failed_check_is_in_the_result(world):
    w = world({"impl-1": CODE, "review-1": CLEAN})
    w.gh(ci="fail")
    r = w.build()
    assert r["state"] == "pr" and r["checks"] == "checks: failed: ci https://ci" and "gh run rerun" in w.out


# ---------------------------------------------------------------- not clean, andon, failing: no push and no PR


def nothing_published(w):
    return not w.pr() and not w.git("ls-remote", "origin", "refs/heads/t-1-x") and (w.app / "IMPLEMENTME.md").exists()


def test_findings_after_round_3_give_no_pr(world):
    w = world({"impl-1": CODE, "review-1": found(BUG), "impl-2": fix(2), "review-2": found(BUG), "impl-3": fix(3), "review-3": found(BUG)})
    r = w.build()
    assert (r["state"], r["rounds"]) == ("not clean", 3) and nothing_published(w) and "x is | wrong" in w.out
    assert "review-4" not in w.labels() and "| result | not clean (round 3 findings" in (w.R / "report.md").read_text()


@pytest.mark.parametrize("change", ["dirty", "files"])
def test_a_reviewer_that_changes_the_repo_gives_no_pr(world, change):
    w = world({"impl-1": CODE, "review-1": {**CLEAN, change: {"README.md": "changed by the reviewer\n"}}})
    r = w.build()
    assert r["state"] == "not clean" and "the reviewer (review-1) changed the repo" in r["reason"] and nothing_published(w)


def test_a_file_that_a_reviewer_left_is_named_in_the_report_and_is_not_in_the_pr(world):
    w = world({"impl-1": CODE, "review-1": {**CLEAN, "dirty": {"notes.txt": "x"}}})
    assert w.build()["state"] == "pr" and "review-1 made or changed files that are not in git: notes.txt" in (w.R / "report.md").read_text()
    assert "notes.txt" not in w.git("show", "--stat", "HEAD~1", "HEAD")


@pytest.mark.parametrize("label", ["impl-1", "review-1", "impl-2"])
def test_a_question_of_an_agent_stops_the_build(world, label):
    cfg = {"impl-1": CODE, "review-1": found(BUG), "impl-2": fix(2)}
    andon = {"andon": {"question": "Which colour?", "why_blocking": "no decision", "options": ["red", "blue"]}}
    cfg[label] = {"answer": {"verdict" if label.startswith("review") else "status": "andon", **andon}}
    w = world(cfg)
    r = w.build()
    assert r["state"] == "andon" and "Which colour?" in w.out and "red; blue" in w.out and "/irs:implementme T-1" in r["next"] and nothing_published(w)


def test_failing_stops_with_no_review_and_no_pr(world):
    w = world({"impl-1": {**CODE, "answer": {"status": "failing", "test_output": "2 failed"}}})
    r = w.build()
    assert r["state"] == "failing" and "2 failed" in r["reason"] and w.labels() == ["impl-1"] and nothing_published(w)


def test_gaps_that_stay_open_stop_the_build(world):
    gap = {**CODE, "answer": {"status": "done", "gaps": ["no test for y"]}}
    w = world({"impl-1": gap, "impl-1b": {**gap, "files": {"src/a.py": "z\n"}}})
    assert w.build()["state"] == "failing" and w.labels() == ["impl-1", "impl-1b"] and nothing_published(w)


def test_done_with_no_commit_is_an_error(world):
    w = world({"impl-1": {"answer": {"status": "done"}}})
    r = w.build()
    assert r["state"] == "failing" and "no commit" in r["reason"] and w.labels() == ["impl-1"] and nothing_published(w)


# ---------------------------------------------------------------- failed and paused: the next start continues


def test_an_agent_with_no_json_is_asked_one_time_then_the_build_fails_and_continues_later(world):
    w = world({"impl-1": CODE, "review-1": {"answer": None}})
    r = w.build()
    assert r["state"] == "failed" and w.labels() == ["impl-1", "review-1", "review-1+"] and nothing_published(w)
    w.cfg({"review-1": CLEAN})
    assert w.build()["state"] == "pr" and w.labels()[3:] == ["review-1"]  # impl-1 does not run again


def test_json_that_comes_at_the_second_request_is_used(world):
    w = world({"impl-1": CODE, "review-1": {"answer": None, "resumed": CLEAN["answer"]}})
    assert w.build()["state"] == "pr"


@pytest.mark.parametrize("bad", [{"verdict": "ok"}, {"verdict": "clean", "findings": [BUG]}, {"verdict": "findings"}, {"verdict": "findings", "findings": ["text"]}])
def test_an_answer_with_a_wrong_form_is_never_clean(world, bad):
    w = world({"impl-1": CODE, "review-1": {"answer": bad, "resumed": bad}})
    assert w.build()["state"] == "failed" and nothing_published(w)


@pytest.mark.parametrize("fail, done", [(["issue", "create"], []), (["pr", "create"], ["impl-1", "review-1"]), (["pr", "list"], ["impl-1", "review-1"])])
def test_a_command_that_fails_is_told_and_the_next_start_continues(world, fail, done):
    w = world({"impl-1": CODE, "review-1": CLEAN})
    w.gh(fail=[fail])
    r = w.build()
    assert r["state"] == "failed" and "HTTP 502" in r["reason"] and " ".join(fail) in r["reason"] and w.labels() == done
    w.gh(fail=[])
    assert w.build()["state"] == "pr", w.out
    assert w.labels() == ["impl-1", "review-1"] and len(w.gh()["issues"]) == 1 and len(w.gh()["prs"]) == 1


def test_an_issue_and_a_pr_that_exist_are_not_made_again(world):
    w = world({"impl-1": CODE, "review-1": CLEAN})
    w.gh(issues=[{"number": 5, "title": "T-1: Add x"}], prs=[{"number": 20, "url": "u", "headRefName": "t-1-x", "body": ""}])
    r = w.build()
    assert r["state"] == "pr" and r["pr"] == "20" and not w.gh_calls("issue", "create") and not w.gh_calls("pr", "create")


def until(test, seconds=20):
    end = time.time() + seconds
    while not test():
        assert time.time() < end
        time.sleep(0.05)


def test_ctrl_c_one_time_lets_the_agent_finish(world):
    w = world({"impl-1": {**CODE, "sleep": 1.5}, "review-1": CLEAN})
    p = w.start_build()
    until((w.tmp / "at-impl-1").exists)
    p.send_signal(signal.SIGINT)
    out, err = p.communicate(timeout=20)
    r = json.loads((w.R / "result.json").read_text())
    assert not err and r["state"] == "paused" and "Press Ctrl+C again" in out and w.labels() == ["impl-1"]
    assert not (w.R / "report.md").exists()
    assert w.build()["state"] == "pr" and w.labels() == ["impl-1", "review-1"]


def test_ctrl_c_two_times_stops_the_agent_and_keeps_its_half_done_work(world):
    w = world({"impl-1": CODE, "review-1": found(BUG), "impl-2": {**fix(2, **{"src/half.py": "half\n"}), "dirty": {"src/new.py": "not committed\n"}, "sleep": 60}})
    p = w.start_build()
    until((w.tmp / "at-impl-2").exists)
    p.send_signal(signal.SIGINT)
    time.sleep(0.3)
    p.send_signal(signal.SIGINT)
    p.communicate(timeout=20)
    assert json.loads((w.R / "result.json").read_text())["state"] == "paused"
    w.cfg({"impl-2": fix(3), "review-2": CLEAN})
    r = w.build()
    assert r["state"] == "pr" and w.labels() == ["impl-1", "review-1", "impl-2", "impl-2", "review-2"]
    old = r["old_branches"][0]
    assert re.match(r"old/t-1-x-impl-2-", old) and w.git("show", f"{old}:src/half.py") == "half" and w.git("show", f"{old}:src/new.py") == "not committed"
    assert not (w.app / "src" / "half.py").exists() and w.git("log", "--format=%s", f"{w.start}..HEAD") == "T-1: done\nimpl-2\nimpl-1"


def test_a_hook_that_refuses_the_half_done_work_stops_and_loses_nothing(world):
    w = world({"impl-1": {**CODE, "dirty": {"src/new.py": "token\n"}, "fail": True}})
    assert w.build()["state"] == "failed"
    hook = w.app / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\necho leak >&2\nexit 1\n")
    hook.chmod(0o755)
    r = w.build()
    assert r["state"] == "failed" and "leak" in r["reason"] and (w.app / "src" / "new.py").read_text() == "token\n"
    assert w.git("branch", "--show-current") == "t-1-x" and not w.git("branch", "--list", "old/*")


def test_a_second_build_of_the_same_item_does_not_start(world):
    w = world({"impl-1": {**CODE, "sleep": 1.5}, "review-1": CLEAN})
    p = w.start_build()
    until((w.tmp / "at-impl-1").exists)
    second = w.start_build()
    assert "already runs" in second.communicate(timeout=20)[0] and second.returncode == 1
    p.communicate(timeout=20)
    assert w.pr() and w.labels() == ["impl-1", "review-1"]


# ---------------------------------------------------------------- a new build after an end that only the owner can change


def test_a_build_after_an_answer_starts_from_zero_and_keeps_the_old_commits(world):
    w = world({"impl-1": {**CODE, "answer": {"status": "andon", "andon": {"question": "Which colour?"}}}})
    assert w.build()["state"] == "andon"
    assert "issue: #" in (w.app / "IMPLEMENTME.md").read_text() and not corrected(w.R, w.app)  # the build put that line in: it is no correction
    old_head = w.git("rev-parse", "HEAD")
    text = (w.app / "IMPLEMENTME.md").read_text()
    (w.app / "IMPLEMENTME.md").write_text(text.replace("It adds x.", "It adds x in red."))
    assert corrected(w.R, w.app)
    w.cfg({"impl-1": CODE, "review-1": CLEAN})
    r = w.build()
    assert r["state"] == "pr" and w.git("rev-parse", r["old_branches"][0]) == old_head
    assert len(w.gh()["issues"]) == 1 and w.gh_calls("issue", "edit") and (w.R / "run-1" / "impl-1.json").exists()
    assert w.git("log", "--format=%s", f"{w.start}..HEAD") == "T-1: done\nimpl-1"


# ---------------------------------------------------------------- the build does not start


@pytest.mark.parametrize("change, why", [
    (lambda w: (w.app / "IMPLEMENTME.md").unlink(), "no IMPLEMENTME.md"),
    (lambda w: (w.app / "IMPLEMENTME.md").write_text(IMPLEMENTME.replace("- none", "- which colour?")), "which colour?"),
    (lambda w: (w.app / "IMPLEMENTME.md").write_text(IMPLEMENTME.replace("`src/a.py`", "src/a.py")), "which files the item changes"),
    (lambda w: w.git("checkout", "-q", "main"), "not t-<n>"),
    (lambda w: (w.app / "README.md").write_text("changed\n"), "not committed"),
    (lambda w: w.gh(fail=[["auth", "status"]]), "gh auth login"),
])
def test_a_build_that_cannot_start_changes_nothing(world, change, why):
    w = world({"impl-1": CODE, "review-1": CLEAN})
    change(w)
    assert w.build() == {} and why in w.out and not w.calls() and not w.gh()["issues"]


# ---------------------------------------------------------------- the form of IMPLEMENTME.md


def test_a_plan_as_the_template_gives_it_has_no_warning(tmp_path):
    (tmp_path / "old.py").touch()
    text = (SHIPIT.parents[1] / "rules" / "parts" / "planner-form-of-implementme.md").read_text().split("```markdown\n")[1].split("```")[0]
    text = text.replace("# T-<n>: <title>", "# T-1: x").replace("- touch: `<path>` (new|edit)", "- touch: `new.py` (new)").replace("- read: `<path>`", "- read: `old.py`")
    assert warnings(text, tmp_path) == []
    assert warnings(text.replace("`new.py`", "`old.py`"), tmp_path) == ["`old.py` is marked (new), but it is in the repo"]
    assert warnings(text.replace("- read: `old.py`", "- read: `gone.py:3-9`"), tmp_path) == ["`gone.py` is not in the repo"]


def test_a_plan_that_is_not_in_the_fixed_form_is_told_and_still_builds(world):
    w = world({"impl-1": CODE, "review-1": CLEAN})
    assert w.build()["state"] == "pr" and "warning, IMPLEMENTME.md is not in the fixed form: no section `## Approach`" in w.out
    assert "no section `## Approach`" in (w.R / "report.md").read_text().split("## Deviations")[1]


# ---------------------------------------------------------------- the report


def test_the_report_has_the_headings_of_the_template(world):
    w = world({"impl-1": CODE, "review-1": found(BUG), "impl-2": fix(2), "review-2": {"answer": {**CLEAN["answer"], "resolved": [{"id": "F-1", "miss_reason": "no test", "spec": "silent"}]}}})
    w.build()
    heads = lambda t: [x for x in t.splitlines() if x.startswith("## ")]  # noqa: E731
    text = (w.R / "report.md").read_text()
    assert heads(text) == heads((SHIPIT / "report-template.md").read_text())
    fixed = json.loads((w.R / "state.json").read_text())["agents"]["impl-2"]["after"][:7]
    assert f"| F-1 | 1 | bug | x is \\| wrong | {fixed} | the task did not name the case: no test |" in text and "| src | 1 | 1 | 0 |" in text and "- [ ] T-1: Add x | done: it works" in text


def test_the_report_goes_to_the_script_of_the_owner(world):
    w = world({"impl-1": CODE, "review-1": CLEAN})
    folder = w.tmp / "Projects" / "shipit-reports"
    folder.mkdir(parents=True)
    (folder / "add-report.sh").write_text(f'#!/bin/sh\ncp "$1" "{w.tmp}/saved.md"\necho "/reports/$2.md"\n')
    (folder / "add-report.sh").chmod(0o755)
    w.build()
    assert re.search(r"Report: /reports/\d{4}-\d\d-\d\d-app-T-1\.md", w.out) and (w.tmp / "saved.md").exists()


def test_the_second_answer_of_a_reviewer_counts(world):
    """shipit asks for a missing proof. Before, a new verdict was dropped, but its file stayed."""
    bare = {"verdict": "clean"}
    w = world({"impl-1": CODE, "review-1": {"answer": bare, "resumed": found(BUG)["answer"]}, "impl-2": fix(2), "review-2": CLEAN})
    assert w.build()["result"] == "clean after round 2" and w.labels() == ["impl-1", "review-1", "review-1+", "impl-2", "review-2"]


def test_a_second_answer_that_asks_the_owner_stops_the_build(world):
    w = world({"impl-1": CODE, "review-1": {"answer": {"verdict": "clean"}, "resumed": {"verdict": "andon", "andon": {"question": "Which?"}}}})
    assert w.build()["state"] == "andon"


def test_a_second_answer_never_drops_a_docs_finding(world):
    docs = {"verdict": "findings", "findings": [DOCS]}
    w = world({"impl-1": CODE, "review-1": {"answer": docs, "resumed": CLEAN["answer"]}, "impl-2": fix(2, **{"README.md": "right\n"}), "review-2": CLEAN})
    w.build()
    assert "impl-2" in w.labels() and "a wrong command" in (w.R / "review-1.json").read_text()


def test_a_wrong_project_file_goes_back_to_the_implementer_one_time(world):
    row = "| Area | Decision | The full rule | Links |\n|---|---|---|---|\n| Data | D-1 | SQLite | {} |\n"
    adr = "- status: accepted\n- plan.md: D-1\n"
    bad = {"src/a.py": "x\n", "docs/decisions.md": row.format("amends D-9"), "docs/adr/0001-a.md": adr}
    w = world({"impl-1": {**CODE, "files": bad}, "impl-1b": {"files": {"docs/decisions.md": row.format("-")}, "answer": {"status": "done"}}, "review-1": {"answer": {**CLEAN["answer"], "notes": ["false text: x"]}}})
    assert w.build()["state"] == "pr", w.out
    assert w.labels() == ["impl-1", "impl-1b", "review-1"] and "D-9, which is not in force" in (w.R / "findings-impl-1.json").read_text()
    assert "false text: x" in (w.R / "report.md").read_text()


# ---------------------------------------------------------------- on the open PR of another item


def on_pr(world, built=True, **cfg):
    """T-1 is built on the open PR `first`, and its build ended. merge(more): the owner merges that PR as one new commit, with more changes."""
    w = world({"impl-1": CODE, "review-1": CLEAN, **cfg})
    w.git("checkout", "-q", "-b", "first", "main")
    (w.app / "src").mkdir()
    (w.app / "src" / "first.py").write_text("a = 1\n")
    w.git("add", "src/first.py")
    w.git("commit", "-q", "-m", "first")
    on = w.git("rev-parse", "HEAD")
    w.git("checkout", "-q", "-B", "t-1-x")
    w.on = on

    def merge(**more):
        folder = w.tmp / "owner"
        w.git("clone", "-q", str(w.tmp / "app.git"), str(folder), cwd=w.tmp)
        (folder / "src").mkdir()
        for name, text in {"first": "a = 1\n", **more}.items():
            (folder / "src" / f"{name}.py").write_text(text)
        w.git("add", ".", cwd=folder)
        w.git("commit", "-q", "-m", "first (#1)", cwd=folder)
        w.git("push", "-q", cwd=folder)
        w.git("fetch", "-q")
    w.merge = merge
    if not built:
        return w
    r = w.build("--wave", "--on", on)
    assert r["state"] == "built" and not w.pr() and w.labels() == ["impl-1", "review-1"], w.out
    assert f"base: {on}" in w.calls()[1]["prompt"]  # the review sees only the change of T-1
    return w


def test_a_build_on_an_open_pr_opens_its_own_pr_after_the_merge(world):
    w = on_pr(world)
    w.merge()
    assert w.build("--wave")["state"] == "pr", w.out
    assert w.labels() == ["impl-1", "review-1"] and w.pr()  # nothing changed: no second review
    assert w.git("diff", "--name-only", "origin/main...HEAD").split() == ["plan.md", "src/a.py"]


def test_a_corrected_plan_after_the_merge_of_the_first_pr_builds_on_main(world):
    w = on_pr(world, built=False, **{"impl-1": {**CODE, "answer": {"status": "andon", "andon": {"question": "Which colour?"}}}})
    assert w.build("--wave", "--on", w.on)["state"] == "andon", w.out
    w.merge()
    (w.app / "IMPLEMENTME.md").write_text((w.app / "IMPLEMENTME.md").read_text().replace("It adds x.", "It adds x in red."))
    w.cfg({"impl-1": CODE, "review-1": CLEAN})
    r = w.build("--wave")
    assert r["state"] == "pr" and r["old_branches"], w.out
    assert w.git("show", "HEAD:src/first.py") == "a = 1" and w.git("diff", "--name-only", "origin/main...HEAD").split() == ["plan.md", "src/a.py"]


def test_the_same_lines_as_the_first_pr_are_no_conflict(world):
    w = on_pr(world, **{"impl-1": {**CODE, "files": {"src/first.py": "a = 2\n"}}})
    w.merge()
    assert w.build("--wave")["state"] == "pr" and w.git("show", "HEAD:src/first.py") == "a = 2", w.out


def test_a_first_pr_that_changed_before_its_merge_gives_a_new_review(world):
    w = on_pr(world)
    w.merge(first="a = 1\nb = 2\n")
    w.cfg({"review-1": found(BUG), "impl-2": fix(2), "review-2": CLEAN})
    r = w.build("--wave")
    assert (r["state"], r["result"]) == ("pr", "clean after round 2"), w.out
    assert w.labels() == ["impl-1", "review-1", "review-1", "impl-2", "review-2"] and len(w.security_calls()) == 2
    assert f"base: {w.git('rev-parse', 'origin/main')}" in w.calls()[2]["prompt"] and (w.R / "before-merge" / "review-1.json").exists()


def test_a_first_pr_that_changed_in_the_same_lines_gives_a_new_plan_and_keeps_the_work(world):
    w = on_pr(world, **{"impl-1": {**CODE, "files": {"src/first.py": "a = 2\n"}}})
    w.merge(first="a = 3\n")
    r = w.build("--wave")
    assert r["state"] == "outdated" and not w.pr() and w.labels() == ["impl-1", "review-1"], w.out
    old = w.git("for-each-ref", "--format=%(refname:short)", "refs/heads/old")
    assert old in r["reason"] and w.git("show", f"{old}:src/first.py") == "a = 2"
