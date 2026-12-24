"""Free tests for skills/shipit/decisions_md.py. Run: uv run --with pytest pytest -q tests/test_decisions_md.py"""
import subprocess
import sys
from pathlib import Path

SHIPIT = Path(__file__).resolve().parents[1] / "skills" / "shipit"
sys.path.insert(0, str(SHIPIT))
from decisions_md import paste, rows, table  # noqa: E402

NEW = """# Decisions in force
| Area | Decision | The full rule | Replaces / amends / builds on |
|---|---|---|---|
| Stack | D-1, D-2 | Python only. | - |
| Data | D-7 | SQLite, one file. | replaces D-3; builds on D-1 |
"""
OLD = "# App\n\n### Decision map\nD-3\n\n### In force\n| Area | Decision | In short | Replaces / amends |\n|---|---|---|---|\n| Data | D-7 | An older rule. | none |\n\n## Chunks\n| x | D-9 | not a decision | y |\n"


def test_rows_of_the_new_layout():
    found = rows(table(NEW, "# App\n"))
    assert list(found) == ["D-1", "D-2", "D-7"] and found["D-7"] == {"area": "Data", "rule": "SQLite, one file.", "links": "replaces D-3; builds on D-1"}


def test_rows_of_the_old_layout_come_from_the_in_force_table_only():
    assert {d: r["rule"] for d, r in rows(table("", OLD)).items()} == {"D-7": "An older rule."}


def test_the_new_file_counts_when_both_exist():
    assert rows(table(NEW, OLD))["D-7"]["rule"] == "SQLite, one file."


def test_no_table_gives_no_rows():
    assert rows(table("", "# App\n")) == {}


PLAN = "# T-1: x\n\n## Decisions that apply\n- D-7: it stores a row\n- D-1 (only: the language): new code\n\n## Files\n- D-7: not here\n"


def test_paste_puts_the_rule_below_each_line_and_a_second_run_changes_nothing():
    once = paste(PLAN, rows(NEW))
    assert "- D-7: it stores a row\n  > SQLite, one file.\n- D-1 (only: the language): new code\n  > Python only.\n\n## Files\n- D-7: not here\n" in once
    assert paste(once, rows(NEW)) == once
    assert "  > MySQL.\n" in paste(once, rows(NEW.replace("SQLite, one file.", "MySQL."))) and "SQLite" not in paste(once, rows(NEW.replace("SQLite, one file.", "MySQL.")))


def test_the_command_reads_the_plan_of_another_repo_and_names_a_decision_that_is_not_in_force(tmp_path):
    app, other = tmp_path / "app", tmp_path / "other"
    (app / "docs").mkdir(parents=True)
    other.mkdir()
    (app / "docs" / "decisions.md").write_text(NEW)
    file = other / "IMPLEMENTME.md"
    file.write_text(PLAN)
    call = lambda: subprocess.run([sys.executable, str(SHIPIT / "decisions_md.py"), "--plan", str(app / "plan.md"), "IMPLEMENTME.md"], cwd=other, capture_output=True, text=True)  # noqa: E731
    assert call().stdout == "2 rules pasted\n" and "  > SQLite, one file." in file.read_text()
    file.write_text(PLAN.replace("- D-1 ", "- D-3 "))
    assert call().returncode == 1 and "not in force: D-3" in call().stderr
