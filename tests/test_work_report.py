"""Free tests of skills/shipit/work_report.py: the report of a build of a work chat. Run: uv run --with pytest pytest tests/test_work_report.py

HOME of each build is a temporary folder, and ADD_REPORT is replaced in this process, so the real add-report.sh never runs.
"""
import json
import re
import shutil
import signal
import time

import pytest

from build_world import BUG, CLEAN, CODE, SHIPIT, found
from test_security_review import FIX, SECURITY
from test_work import TASK, Chat

import failure_report  # noqa: E402
import work_report  # noqa: E402

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")


class Reports(Chat):
    """A work chat whose Mac has a false add-report.sh. It keeps each saved report in saved/<name>.md."""

    def __init__(self, tmp, cfg, **more):
        super().__init__(tmp, cfg, **more)
        folder = tmp / "Projects" / "shipit-reports"
        folder.mkdir(parents=True)
        (tmp / "saved").mkdir()
        self.script = folder / "add-report.sh"
        self.script.write_text(f'#!/bin/sh\necho "$2" >> "{tmp}/saves"\ncp "$1" "{tmp}/saved/$2.md"\necho "/reports/$2.md"\n')
        self.script.chmod(0o755)

    def saves(self):
        return (self.tmp / "saves").read_text().split() if (self.tmp / "saves").exists() else []

    def report(self):
        return (self.tmp / "saved" / f"{self.saves()[-1]}.md").read_text()


@pytest.fixture
def chat(tmp_path, monkeypatch):
    def make(cfg, **more):
        c = Reports(tmp_path, cfg, **more)
        monkeypatch.setattr(failure_report, "ADD_REPORT", c.script)  # for a save in this process
        return c
    return make


def part(report, heading):
    return report.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0].strip()


def heads(text):
    return [x for x in text.splitlines() if x.startswith("## ")]


def test_a_clean_build_saves_a_report_in_the_form_of_an_item_report(chat):
    c = chat({"impl-1": CODE, "review-1": CLEAN})
    assert c.work()["state"] == "pr", c.out
    name, = c.saves()
    text = c.report()
    assert re.fullmatch(r"\d{4}-\d\d-\d\d-app-work-app", name) and text.startswith("# Work report: app work-app The app says x\n")
    template = heads((SHIPIT / "report-template.md").read_text())
    at = template.index("## Cost")
    assert heads(text) == [*template[:at], "## Notes of the chat", *template[at:]]
    rows = lambda t: [x.split("|")[1].strip() for x in part(t, "Facts").splitlines()]
    assert rows(text) == rows((SHIPIT / "report-template.md").read_text())
    assert "| item | work-app: The app says x |" in text and "| mode | work chat |" in text and "| result | clean after round 1 |" in text and "| PR | #20 |" in text
    assert re.search(r"\| skill versions \| home-work [\d.]+, implementer-build [\d.]+, [^|]*reviewer-round1 [\d.]+[^|]* \|", text) and ", plan " not in part(text, "Facts")
    assert part(text, "Task") == "The app says x\nThe app says x." and part(text, "Notes of the chat") == "none"
    assert "| impl-1 | 1 | 3 | 1.0 |" in part(text, "Cost") and "- Review rounds: 1." in text and "| src | 1 |" in text
    assert "/irs:" not in part(text, "Next") and "work chat" in part(text, "Next")


def test_the_number_of_the_chat_is_in_the_name(chat):
    c = chat({"impl-1": CODE, "review-1": CLEAN}, github=False)
    folder = c.tmp / "app-worktrees" / "work-fix-7"
    c.git("worktree", "add", "-q", "-b", "work-fix-7", str(folder))
    c.app, c.place = folder, c.place.parent / "work-fix-7"
    c.place.mkdir()
    assert c.work()["state"] == "pr", c.out
    assert c.saves()[0].endswith("-app-work-7") and "| item | work-7: " in c.report() and "| PR | no PR |" in c.report()


def test_a_failed_build_saves_a_report_with_its_reason(chat):
    c = chat({"impl-1": {"fail": True}})
    assert c.work()["state"] == "failed"
    assert re.search(r"\| result \| failed \(impl-1 gave no result: .*usage limit.*\) \|", c.report()), c.report()


def test_no_security_text_is_in_the_report(chat):
    finding = SECURITY["answer"]["findings"][0]
    secret = {"text": "src/x.py:3: SECRETNOTE", "security": True}
    fixed = {"answer": {**CLEAN["answer"], "resolved": [{"id": "S-1", "miss_reason": "SECRETMISS", "spec": "named"}, {"id": "F-1", "miss_reason": "no test", "spec": "SECRETSPEC"}], "notes": [secret]}}
    c = chat({"impl-1": CODE, "review-1": found(BUG), "security-1": SECURITY, "impl-2": FIX, "review-2": fixed})
    assert c.work()["state"] == "pr", c.out
    text = c.report()
    for word in ("SECRETNOTE", "SECRETMISS", "SECRETSPEC", finding["title"], finding["impact"]):
        assert word not in text
    assert "| S-1 | 1 | security | security finding (text not in the report), class: CWE-770 |" in text and "| the task named the case: not shown |" in text and "| no test |" in text
    assert "security: security note 1 (text not in the report)" in text and "x is \\| wrong" in text


@pytest.mark.parametrize("rule, shown", [("CWE-770", "CWE-770"), ("SECRETRULE, see CWE-89 and CWE-22", "CWE-89"), ("secret-hole-in-the-login", "not known"), ("CWE-1234567", "not known"), ("cwe-22", "not known"),
                                         ("", "not known"), (None, "not known"), (770, "not known")])
def test_the_class_of_a_security_finding_is_only_a_cwe_number(rule, shown):
    review = {"findings": [{"id": "S-1", "type": "security", "problem": "SECRETHOLE", "rule": rule, "evidence": "SECRETPROOF"}, {"id": "F-1", "type": "bug", "problem": "x", "rule": "CWE-1"}]}
    hidden, plain = work_report.safe_review(review, {"S-1"})["findings"]
    assert hidden == {"id": "S-1", "type": "security", "problem": f"security finding (text not in the report), class: {shown}"} and plain == review["findings"][1]


def test_a_finding_with_no_rule_has_no_known_class():
    assert work_report.kind({}) == "not known"


def test_a_plain_note_of_an_agent_is_not_in_the_report_of_a_build_with_a_security_finding(chat):
    fix = {**FIX, "answer": {**FIX["answer"], "notes": ["src/a.py: SECRETPICK (security pick)"]}}
    c = chat({"impl-1": CODE, "review-1": CLEAN, "security-1": SECURITY, "impl-2": fix, "review-2": CLEAN})
    assert c.work()["state"] == "pr", c.out
    assert "SECRETPICK" not in c.report() and "note 1 (text not in the report)" in c.report()


def test_the_reason_of_a_build_that_is_not_clean_has_no_security_text(chat):
    later = found({**BUG, "id": "S-1", "type": "security", "problem": "SECRETHOLE"}, BUG)
    c = chat({"impl-1": CODE, "review-1": CLEAN, "security-1": SECURITY, "impl-2": FIX, "review-2": later, "impl-3": {"files": {"src/a.py": "3\n"}}, "review-3": later})
    assert c.work()["state"] == "not clean", c.out
    text = c.report()
    assert "SECRETHOLE" not in text and SECURITY["answer"]["findings"][0]["title"] not in text
    assert "| result | not clean (round 3 findings: S-1: security finding (text not in the report)" in text and "x is \\| wrong" in part(text, "Facts")


def test_a_question_after_a_security_finding_is_not_in_the_report(chat):
    ask = {"answer": {"status": "andon", "andon": {"question": "SECRETASK"}}}
    c = chat({"impl-1": CODE, "review-1": CLEAN, "security-1": SECURITY, "impl-2": ask})
    assert c.work()["state"] == "andon", c.out
    assert "SECRETASK" not in c.report() and "| result | andon (text not in the report" in c.report()


def test_the_commands_of_the_token_tables_are_cut_when_there_is_a_security_finding():
    table = "| agent | step | tokens | carried | tag |\n|---|---|---|---|---|\n| review-1 | `Bash echo SECRET \\| x` | 1,000 | 5 | error |\n| impl-1 | `Read a/b.py` | 2 | 3 | reread |"
    cut = work_report.cut_steps(table)
    assert "SECRET" not in cut and "| review-1 | `Bash` | 1,000 | 5 | error |" in cut and "| impl-1 | `Read` | 2 | 3 | reread |" in cut


def test_a_paused_build_saves_none_and_the_build_that_continues_it_saves_one(chat):
    c = chat({"impl-1": CODE, "review-1": {**CLEAN, "sleep": 30}, "security-1": {"sleep": 30}})
    (c.place / "instructions.md").write_text(TASK)
    p = c.popen()
    end = time.time() + 20
    while not (c.tmp / "at-review-1").exists() and time.time() < end:
        time.sleep(0.05)
    p.send_signal(signal.SIGTERM)
    p.communicate(timeout=20)
    assert json.loads((c.place / "result.json").read_text())["state"] == "paused" and not c.saves()
    c.cfg({"review-1": CLEAN})
    assert c.go_on()["state"] == "pr" and len(c.saves()) == 1


def test_a_build_that_never_started_an_agent_saves_none(chat):
    c = chat({})
    assert c.work(TASK.replace("# The app says x\n", ""))["state"] == "stopped" and not c.saves()


def test_a_build_that_the_app_starts_again_after_a_usage_limit_saves_none(chat):
    c = chat({"impl-1": {"full": ["claude", "codex"]}})
    r = c.work()
    assert r["state"] == "failed" and "reached their usage limits" in r["reason"] and not c.saves(), c.out


@pytest.mark.parametrize("script", ['#!/bin/sh\necho no >&2\nexit 1\n', "not a program\n"])
def test_a_save_that_fails_does_not_change_the_end_of_the_build(chat, script):
    c = chat({"impl-1": CODE, "review-1": CLEAN})
    c.script.write_text(script)
    (c.place / "instructions.md").write_text(TASK)
    p = c.popen()
    out = p.communicate(timeout=60)[0]
    r = json.loads((c.place / "result.json").read_text())
    assert p.returncode == 0 and r["state"] == "pr" and "saved_report" not in r and "not saved" in out, out


def test_a_report_that_cannot_be_written_does_not_change_the_end_of_the_build(chat):
    c = chat({"impl-1": CODE, "review-1": CLEAN})
    (c.place / "report.md").mkdir()  # no file can be written here
    assert c.work()["state"] == "pr" and "report: not written" in c.out and not c.saves()


def test_the_lines_of_the_chat_are_in_one_report_only(chat):
    c = chat({"impl-1": CODE, "review-1": CLEAN})
    work_report.note(c.place, "- The request was not clear.\n\nThe owner corrected the label.")
    c.work()
    assert part(c.report(), "Notes of the chat") == "- The request was not clear.\n- The owner corrected the label."
    c.cfg({"impl-1": {"files": {"src/b.py": "b\n"}}, "review-1": CLEAN})
    work_report.note(c.place, "A rule was missing.")
    c.work()
    assert part(c.report(), "Notes of the chat") == "- A rule was missing." and "| mode | work chat |" in c.report()


def test_a_note_after_a_saved_report_saves_it_again(chat):
    c = chat({"impl-1": CODE, "review-1": CLEAN})
    work_report.again(c.place)  # no report yet
    c.work()
    first = c.report()
    work_report.note(c.place, "The owner corrected the label.")
    work_report.again(c.place)
    assert c.saves() == [c.saves()[0]] * 2
    assert c.report() == first.replace("| mode | work chat |", "| mode | work chat (notes added after the build) |").replace("## Notes of the chat\nnone", "## Notes of the chat\n- The owner corrected the label.")
    work_report.again(c.place)  # no new line
    assert len(c.saves()) == 2


def test_a_note_while_a_build_is_not_at_its_end_waits_for_that_build(chat):
    c = chat({"impl-1": CODE, "review-1": CLEAN})
    c.work()
    c.cfg({"impl-1": {"full": ["claude", "codex"]}})
    c.work()  # it waits for the usage limit
    work_report.note(c.place, "A rule was wrong.")
    work_report.again(c.place)
    assert len(c.saves()) == 1


def test_a_note_with_no_line_is_refused(tmp_path):
    with pytest.raises(ValueError):
        work_report.note(tmp_path, " \n- \n")


def test_a_test_failure_shows_and_its_text_goes_out_with_a_security_finding(chat, tmp_path):
    failed = [{"test": "tests/integration/test_a.py::test_SECRETNAME", "value": "real bug", "why": "SECRETCAUSE"}]
    code = {**CODE, "answer": {**CODE["answer"], "test_failures": failed}}
    for name, more, shows in (("open", {}, True), ("hidden", {"security-1": SECURITY, "impl-2": FIX, "review-2": CLEAN}, False)):
        (tmp_path / name).mkdir()
        c = Reports(tmp_path / name, {"impl-1": code, "review-1": CLEAN, **more})
        assert c.work()["state"] == "pr", c.out
        value = part(c.report(), "Outcome").split("### Value of the tests\n")[1]
        assert value.startswith("- integration | real bug | ") and ("SECRETNAME" in value and "SECRETCAUSE" in value) == shows
        assert shows or "SECRET" not in c.report()
