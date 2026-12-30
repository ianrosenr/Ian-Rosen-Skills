"""The value of the tests: which kind failed, why, and which bugs no test showed."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "shipit"))
import implementme_md  # noqa: E402
import test_value  # noqa: E402

UNIT, FLOW = "tests/test_price.py::test_sum", "tests/integration/test_order.py::test_order"


def fail(test, value, why="a cause"):
    return {"test": test, "value": value, "why": why}


def test_the_path_gives_the_kind_and_not_the_name_of_the_test():
    assert test_value.kind(FLOW) == "integration"
    assert test_value.kind("web/integration/order.spec.ts") == "integration"
    assert test_value.kind("web/e2e/order.spec.ts") == "end-to-end"
    assert test_value.kind("tests/test_price.py::test_integration_fee") == "unit"


def test_a_value_that_is_not_in_the_list_shows_and_is_not_a_real_bug():
    found = test_value.failures([{"test_failures": [fail(UNIT, "bug, I think"), "text", {"value": "flaky"}]}, {}])
    assert [(f["kind"], f["value"]) for f in found] == [("unit", "no value given")]


def test_a_missed_bug_counts_one_time_for_all_rounds():
    bug = {"id": "F-1", "type": "bug", "would_catch": "integration"}
    assert len(test_value.missed([{"findings": [bug, {"id": "F-2", "type": "docs", "would_catch": "unit"}]}, {"findings": [bug]}])) == 1


def test_a_run_folder_gives_the_failures_of_the_build_and_of_its_comments(tmp_path):
    (tmp_path / "comments-1").mkdir()
    (tmp_path / "impl-1.json").write_text(json.dumps({"test_failures": [fail(UNIT, "old test")]}))
    (tmp_path / "comments-1" / "impl-1.json").write_text(json.dumps({"test_failures": [fail(FLOW, "real bug")]}))
    (tmp_path / "review-1.json").write_text(json.dumps({"findings": [{"id": "F-1", "type": "bug", "would_catch": "integration"}]}))
    fails, bugs = test_value.of_run(tmp_path)
    assert [f["kind"] for f in fails] == ["unit", "integration"]
    assert len(bugs) == 1


def test_few_failures_give_no_comparison():
    fails = test_value.failures([{"test_failures": [fail(UNIT, "old test")] * 10 + [fail(FLOW, "real bug")] * 9}])
    assert "Too few failures to compare: 10 unit and 9 integration" in test_value.reading(fails, [])[0]


def test_enough_failures_give_the_share_of_real_bugs():
    fails = test_value.failures([{"test_failures": [fail(UNIT, "old test")] * 8 + [fail(UNIT, "real bug")] * 2 + [fail(FLOW, "real bug")] * 10}])
    text = test_value.table(fails, [], {"unit": 40, "integration": 9, "end-to-end": 1})
    assert "| unit | 40 | 2 | 8 | 0 | 0 | 0 | 0 |" in text
    assert "unit 20%, integration 100%" in text


def test_the_suite_counts_each_kind(tmp_path):
    (tmp_path / "tests" / "integration").mkdir(parents=True)
    (tmp_path / "tests" / "test_a.py").write_text("def test_a():\n    pass\n\n\nclass TestB:\n    async def test_b(self):\n        pass\n\n    def helper(self):\n        pass\n")
    (tmp_path / "tests" / "integration" / "test_c.py").write_text("def test_c():\n    pass\n")
    (tmp_path / "web.test.ts").write_text('describe("x", () => {\n  it("a", () => {})\n  test.each([1])("b", () => {})\n})\n')
    for args in (["init", "-q"], ["add", "."], ["-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-qm", "x"]):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    assert test_value.suite(tmp_path, "HEAD") == {"unit": 4, "integration": 1, "end-to-end": 0}
    assert test_value.suite(tmp_path) == {"unit": 0, "integration": 0, "end-to-end": 0}  # no origin/main


def test_an_item_report_shows_each_failure_and_each_missed_bug():
    text = test_value.item_text([{"test_failures": [fail(FLOW, "real bug", "two\nlines")]}], [{"findings": [{"id": "F-1", "type": "bug", "would_catch": "none"}]}])
    assert text == f"- integration | real bug | `{FLOW}` | two lines\n- missed bug F-1 | would show it: none"
    assert test_value.item_text([{}], [{}]) == "none"


def test_plan_check_asks_for_the_integration_line(tmp_path):
    def asks(line):
        return any("- integration:" in w for w in implementme_md.warnings(f"# T-1\n\n## Tests\n{line}\n", tmp_path))

    assert asks(f"- `{UNIT}`: asserts the sum")
    assert asks("- integration: none:")
    assert asks(f"- integration: `{UNIT}`: asserts the sum")
    assert not asks(f"- integration: `{FLOW}`: sends an order, asserts the order shows")
    assert not asks("- integration: none: only a text changes")
