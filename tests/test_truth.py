"""Free tests for skills/shipit/truth.py. Run: uv run --with pytest pytest -q tests/test_truth.py"""
import subprocess
import sys
from pathlib import Path

import pytest

TRUTH = Path(__file__).resolve().parents[1] / "skills" / "shipit" / "truth.py"
LONG = "It is always stored in one SQLite file on the server disk. No other service opens the file. Max 5 GB, then the app refuses new rows."
HEAD = "# Decisions in force\n\n| Area | Decision | The full rule | Replaces / amends / builds on |\n|---|---|---|---|\n"
ROWS = HEAD + f"| Stack | D-1 | {LONG} | - |\n| Data | D-3 | The `backup.sh` job copies the file to `Glacier` each night. {LONG} | replaces D-2; amends D-1 |\n"


def adr(n, status="accepted"):
    return f"# 000{n}: x\n\n- status: {status}\n- chunk: 1\n- plan.md: D-{n}\n\n## Decision\n- R-1: a rule\n"


APP = {
    "docs/decisions.md": ROWS,
    "docs/adr/0001-a.md": adr(1), "docs/adr/0002-b.md": adr(2, "superseded by 0003"), "docs/adr/0003-c.md": adr(3),
    "docs/hosting.md": "The disk (D-1).\n", "docs/README.md": "docs\n", "src/README.md": "- `GET /api/x`: x\n- `old.py`: x\n",
    "docs/architecture/a.d2": "a\n", "docs/architecture/a.svg": "a\n",
    "src/app.py": '@app.get("/api/x")\ndef x(): ...\n', "src/old.py": "1\n",
    "AGENTS.md": "## Rules\n- One file (D-1).\n\n## Layout\n- `docs/`: d\n- `src/`: s\n",
    "plan.md": "# App\n\n## Chunks\n### Chunk 1: A | status: ready\n- [x] T-1: Old: uses D-2 (after: none)\n\n- [ ] T-2: New: D-3, rule 0003/R-1 (after: none) (rests on other D-77: f)\n",
}


@pytest.fixture
def app(tmp_path):
    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=tmp_path, check=True, capture_output=True)

    def write(files):
        for name, text in files.items():
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink() if text is None else path.write_text(text)

    def truth(change, *args, start=APP):
        """Commit `start`, make the change with no commit, run truth.py. Return (exit code, its lines)."""
        git("init", "-q", "-b", "main")
        write(start)
        git("add", ".")
        git("commit", "-q", "-m", "start")
        write(change)
        r = subprocess.run([sys.executable, str(TRUTH), "--base", "main", *args], cwd=tmp_path, capture_output=True, text=True)
        assert not r.stderr, r.stderr
        return r.returncode, r.stdout.splitlines()

    return truth


def test_a_correct_app_has_no_problem(app):
    assert app({}, "--all") == (0, ["truth: 0 to correct"])


def test_the_old_layout_is_not_checked(app):
    code, out = app({}, start={"plan.md": "## Decisions\n"})
    assert code == 0 and "old layout" in out[0]


@pytest.mark.parametrize("change, text", [
    ({"docs/decisions.md": ROWS + "| Data | D-4 | x\n"}, "cannot be read"),
    ({"docs/decisions.md": None}, "no row can be read"),
    ({"docs/decisions.md": ROWS + f"| Data | D-1 | {LONG} | - |\n"}, "D-1 has two rows"),
    ({"docs/decisions.md": ROWS + f"| Data | D-4 | {LONG} | - |\n"}, "D-4 has no ADR"),
    ({"docs/adr/0004-d.md": adr(4)}, "D-4 has no row"),
    ({"docs/adr/0004-d.md": adr(1)}, "D-1 also belongs to"),
    ({"docs/adr/0001-a.md": adr(1, "superseded by 0003")}, "`superseded`, but D-1 has a row"),
    ({"docs/decisions.md": ROWS.replace("replaces D-2; amends D-1", "replaces D-1")}, "replaces D-1, but D-1 still has a row"),
    ({"docs/decisions.md": ROWS.replace("amends D-1", "amends D-2")}, "amends D-2, which is not in force"),
    ({"docs/decisions.md": ROWS.replace("| - |", "| amended by D-3 |")}, "says `amended by`"),
    ({"AGENTS.md": APP["AGENTS.md"].replace("(D-1)", "(D-2)")}, "AGENTS.md names D-2"),
    ({"docs/hosting.md": "The disk (D-2).\n"}, "docs/hosting.md names D-2"),
    ({"plan.md": APP["plan.md"].replace("New: D-3", "New: D-2")}, "plan.md T-2 names D-2"),
    ({"plan.md": APP["plan.md"].replace("0003/R-1", "0003/R-9")}, "names 0003/R-9, which does not exist"),
    ({"plan.md": APP["plan.md"].replace("## Chunks", "## Decisions\n\n## Chunks")}, "plan.md has a part `Decisions`"),
    ({"src/old.py": None}, "src/README.md still names src/old.py"),
    ({"docs/architecture/a.d2": "b\n"}, "a.d2 changed, and docs/architecture/a.svg did not"),
])
def test_a_new_error_blocks(app, change, text):
    code, out = app(change)
    assert code == 1 and any(x.startswith("block: ") and text in x for x in out), out


def test_an_error_that_main_has_does_not_block(app):
    broken = {**APP, "AGENTS.md": APP["AGENTS.md"].replace("(D-1)", "(D-2)")}
    assert app({"src/app.py": APP["src/app.py"] + "\n"}, start=broken) == (0, ["truth: 0 to correct"])


@pytest.mark.parametrize("change, text", [
    ({"src/app.py": APP["src/app.py"] + '@app.post("/api/y")\n'}, "does not name the route POST /api/y"),
    ({"src/app.py": 'import os\nos.environ["NEW_KEY"]\n'}, "no README names the setting NEW_KEY"),
    ({"src/app.py": "# D-2: x\n"}, "src/app.py names D-2, which is replaced"),
    ({"new/a.py": "1\n"}, "the Layout has no line for new/"),
    ({"docs/decisions.md": ROWS.replace("| Stack | D-1 | " + LONG, "| Stack | D-1 | SQLite")}, "row D-1 is short"),
    ({"docs/decisions.md": ROWS.replace("5 GB", "6 GB")}, "the rule of D-1 changed"),
    ({"docs/adr/0001-a.md": adr(1) + "- R-2: another\n"}, "0001-a.md changed, and row D-1 did not"),
])
def test_a_warning_does_not_block(app, change, text):
    code, out = app(change)
    assert code == 0 and any(x.startswith("warn: ") and text in x for x in out), out


def test_refs_lists_the_lines_with_the_id_and_with_a_rare_name_of_the_old_rule(app):
    more = {**APP, "deploy/README.md": "Run `backup.sh` by hand.\nThe files are in Glacier.\n", "src/b.py": "# D-3\n"}
    code, out = app({"docs/decisions.md": ROWS.replace("Glacier", "Nearline")}, "refs", "D-3", start=more)
    assert code == 0 and [x.split(": ", 1)[0] for x in out] == ["deploy/README.md:1", "deploy/README.md:2", "docs/decisions.md:5", "plan.md:7", "src/b.py:1"]  # row D-1 has "SQLite" too


def test_a_defect_of_the_script_does_not_stop_a_pr(tmp_path):
    r = subprocess.run([sys.executable, str(TRUTH)], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.startswith("warn: truth.py could not check")
