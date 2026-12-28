"""Free tests for skills/shipit/security_review.py, with a fake `claude` and the real scripts of vendor/security-audit (they need Node.js).

Run: uv run --with pytest pytest tests/test_security_review.py
"""
import json
import shutil
import sys

import pytest

from build_world import BUG, CLEAN, CODE, DOCS, PROOF, SHIPIT, World, found

sys.path.insert(0, str(SHIPIT))
import automerge  # noqa: E402

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
HOLE = {"title": "No limit", "severity": "low", "confidence": "high", "category": "dos", "cwe": "CWE-770", "file": "src/a.py", "line": 1, "attacker": "a stranger", "path": "input -> src/a.py:1",
        "missing_control": "a limit", "impact": "It fills the memory.", "fix": "Add a limit.", "change": "introduced"}
SECURITY = {"answer": {"findings": [HOLE]}}
FIX = {"files": {"src/a.py": "limited\n"}, "answer": {"status": "done", "fixed": ["S-1"]}}


@pytest.fixture
def world(tmp_path):
    return lambda cfg, **more: World(tmp_path, cfg, **more)


def test_a_low_finding_is_fixed_before_the_pr_and_the_pr_does_not_name_it(world):
    w = world({"impl-1": CODE, "review-1": CLEAN, "security-1": SECURITY, "impl-2": FIX, "review-2": CLEAN})
    r = w.build()
    assert (r["state"], r["result"], r["findings"]) == ("pr", "clean after round 2", 1), w.out
    assert w.labels() == ["impl-1", "review-1", "impl-2", "review-2"]
    for call in w.calls()[2:]:
        assert '"id": "S-1"' in call["prompt"] and "src/a.py:1" in call["prompt"] and "Add a limit." in call["prompt"]
    assert "No limit" not in w.pr()["body"]
    report = (w.R / "report.md").read_text()
    assert "| S-1 | 1 | security | No limit. It fills the memory. |" in report and "| security-1 | 0.25 |" in report and r["usd"] == 4.25


def test_the_agent_only_reads_and_gets_the_change(world):
    w = world({"impl-1": CODE, "review-1": CLEAN})
    assert w.build()["result"] == "clean after round 1"
    call, = w.security_calls()
    assert call["args"][call["args"].index("--tools") + 1] == "Read,Grep,Glob" and "+++ b/src/a.py" in call["prompt"]
    assert json.loads((w.R / "security-1.json").read_text())["verdict"] == "clean"


def test_both_reviews_run_at_the_same_time_and_their_findings_go_to_one_fix(world):
    w = world({"impl-1": CODE, "review-1": {**found(BUG), "sleep": 2}, "security-1": {**SECURITY, "sleep": 2}, "impl-2": FIX, "review-2": CLEAN})
    assert w.build()["findings"] == 2
    at = [(w.tmp / f"at-{x}").stat().st_mtime for x in ("review-1", "security-1")]
    assert abs(at[0] - at[1]) < 2 and '"S-1"' in w.calls()[2]["prompt"] and '"F-1"' in w.calls()[2]["prompt"]


def test_a_text_fix_with_a_security_finding_gets_a_second_review(world):
    w = world({"impl-1": CODE, "review-1": found(DOCS, proof=[PROOF]), "security-1": SECURITY, "impl-2": FIX, "review-2": CLEAN})
    assert w.build()["result"] == "clean after round 2"


def test_a_change_of_documents_starts_no_agent(world):
    w = world({"impl-1": {**CODE, "files": {"README.md": "new\n"}}, "review-1": {"answer": {"verdict": "clean"}}})
    assert w.build()["state"] == "pr" and not w.security_calls() and "skipped" in (w.R / "security-1.json").read_text()


@pytest.mark.parametrize("answer, calls", [({"answer": None}, 2), ({"answer": {"findings": [{"title": "half"}]}}, 2), ({"fail": True}, 2)])
def test_a_review_that_does_not_run_is_never_clean(world, answer, calls):
    w = world({"impl-1": CODE, "review-1": CLEAN, "security-1": answer})
    assert w.build()["state"] == "pr" and len(w.security_calls()) == calls and "the security review did not run" in w.out
    pr = {"headRefOid": w.git("rev-parse", "HEAD")}
    assert "the security review did not run" in automerge.reasons(w.app, pr, w.R, "clean after round 1", True)


def test_a_build_that_continues_does_not_run_it_again(world):
    w = world({"impl-1": CODE, "review-1": CLEAN, "security-1": SECURITY, "impl-2": {"fail": True}})
    assert w.build()["state"] == "failed"
    w.cfg({"impl-2": FIX, "review-2": CLEAN})
    assert w.build()["result"] == "clean after round 2" and len(w.security_calls()) == 1


def test_a_question_of_the_reviewer_keeps_the_answer_and_the_cost(world):
    w = world({"impl-1": CODE, "review-1": {"answer": {"verdict": "andon", "andon": {"question": "Which?"}}}, "security-1": SECURITY})
    r = w.build()
    assert r["state"] == "andon" and r["usd"] == 2.25 and json.loads((w.R / "security-1.json").read_text())["findings"]


def test_the_copy_is_not_a_skill_so_no_other_session_loads_it():
    assert not [p for p in (SHIPIT.parents[1] / "vendor").rglob("*") if p.name.lower() == "skill.md"]
