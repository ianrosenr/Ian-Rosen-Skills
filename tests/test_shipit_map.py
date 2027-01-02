"""The shipit map (docs/shipit-map/shipit_map.py): a change of a source needs a look at its entry, and the page is always made."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

MAP = Path(__file__).resolve().parents[1] / "docs" / "shipit-map"
WAVE = "skills/shipit/wave.py"
ENTRY = f"docs/shipit-map/files/{WAVE}.toml"
STEPS = "docs/shipit-map/runs/demo/start.toml"
STEP = """title = "Start"
[[step]]
id = "pick"
title = "It picks the items"
uses = ["skills/shipit/wave.py::pick"]
text = "It reads the plan."
"""


@pytest.fixture
def repo(tmp_path):
    """A small repo with one source, its entry and one step. Its branch `work` starts at `main`."""
    write(tmp_path, {
        WAVE: "def pick():\n    return 1\n\n\ndef end():\n    return 2\n",
        ENTRY: 'job = "It runs the wave."\nwhen = "At the start."\n',
        "docs/shipit-map/runs/demo/run.toml": 'title = "Demo"\nparts = ["start"]\n',
        STEPS: STEP,
        "rules/contracts.json": '{"modes": {}}',
        "docs/shipit-map/files/rules/contracts.json.toml": 'job = "The contracts."\nwhen = "At each start."\n',
        "docs/shipit-map/template.html": "<script>const MAP = /*MAP-DATA*/null;</script>",
        "home/home.py": "import wave\n",
    })
    shutil.copy(MAP / "shipit_map.py", tmp_path / "docs/shipit-map/")
    git(tmp_path, "init", "-q", "-b", "main")
    commit(tmp_path, "start")
    git(tmp_path, "checkout", "-q", "-b", "work")
    return tmp_path


def write(repo, files):
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)


def git(repo, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.hooksPath=/dev/null", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def commit(repo, message):
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", message)


def tool(repo, *words):
    p = subprocess.run([sys.executable, "docs/shipit-map/shipit_map.py", *words], cwd=repo, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def change(repo, old, new, path=WAVE):
    write(repo, {path: (repo / path).read_text().replace(old, new)})


def test_no_change_needs_nothing(repo):
    assert tool(repo, "check") == (0, "No file of shipit changed: the map needs nothing.\n")


def test_a_changed_source_names_its_entry_and_its_step(repo):
    change(repo, "return 1", "return 3")
    code, text = tool(repo, "check")
    assert code == 1
    assert ENTRY in text and f"{STEPS}:3  It picks the items" in text and "changed: pick" in text
    assert tool(repo, "todo")[0] == 0  # `todo` only tells


def test_a_step_of_another_function_is_not_named(repo):
    change(repo, "return 2", "return 3")
    code, text = tool(repo, "check")
    assert code == 1 and STEPS not in text


def test_a_changed_entry_is_enough(repo):
    change(repo, "return 1", "return 3")
    change(repo, "At the start.", "After the lock.", ENTRY)
    assert tool(repo, "check")[0] == 0


@pytest.mark.parametrize("line, code", [
    (f"Map-ok: {WAVE} only a limit changed, and the entry does not name it", 0),
    (f"Map-ok: {WAVE}", 1),
    (f"Map-ok: {WAVE} ok", 1),
    ("Map-ok: skills/shipit/build.py only a limit changed", 1),
])
def test_a_line_in_a_commit_says_why_the_entry_stays(repo, line, code):
    change(repo, "return 1", "return 3")
    commit(repo, f"A new limit\n\n{line}")
    assert tool(repo, "check")[0] == code


def test_a_comment_is_no_change_of_the_code(repo):
    change(repo, "def end", "# the end\ndef end")
    assert tool(repo, "check")[0] == 0


@pytest.mark.parametrize("text, code", [('{"modes": {"a": {"version": "2"}}}', 0), ('{"modes": {"a": {"version": "1", "new_key": 1}}}', 1)])
def test_a_value_of_a_contract_needs_no_look(repo, text, code):
    git(repo, "checkout", "-q", "main")
    write(repo, {"rules/contracts.json": '{"modes": {"a": {"version": "1"}}}'})
    commit(repo, "a mode")
    git(repo, "checkout", "-q", "-B", "work")
    write(repo, {"rules/contracts.json": text})
    assert tool(repo, "check")[0] == code


def test_a_new_source_needs_an_entry(repo):
    write(repo, {"skills/shipit/new.py": "X = 1\n"})
    code, text = tool(repo, "check")
    assert code == 1 and "Write docs/shipit-map/files/skills/shipit/new.py.toml" in text


def test_a_deleted_source_needs_its_entry_and_steps_gone(repo):
    (repo / WAVE).unlink()
    code, text = tool(repo, "check")
    assert code == 1 and f"Delete {ENTRY}" in text and "there is no such file" in text


def test_a_renamed_function_breaks_its_step(repo):
    change(repo, "def pick", "def choose")
    change(repo, "At the start.", "After the lock.", ENTRY)
    code, text = tool(repo, "check")
    assert code == 1 and "`skills/shipit/wave.py::pick`: there is no such function" in text


@pytest.mark.parametrize("entry", ['job = "x"\n', 'job = "x"\nwhen = "y"\nnote = "z"\n', 'job = "x"\nwhen = "y"\ndetail = "z"\n', "job = x"])
def test_a_wrong_entry_is_refused(repo, entry):
    write(repo, {ENTRY: entry})
    change(repo, "return 1", "return 3")
    assert tool(repo, "check")[0] == 1


@pytest.mark.parametrize("files, text", [
    ({ENTRY: "job = x"}, ENTRY),
    ({ENTRY: 'job = "x"\n'}, "`when` is missing"),
    ({"docs/shipit-map/files/skills/shipit/gone.py.toml": 'job = "x"\nwhen = "y"\n'}, "gone.py.toml: shipit has no such file"),
    ({"docs/shipit-map/runs/demo/run.toml": 'title = "Demo"\nparts = ["start", "end"]\n'}, "end.toml: this file is missing"),
    ({"docs/shipit-map/runs/demo/end.toml": STEP}, "end.toml: run.toml does not name this part"),
    ({STEPS: STEP.replace("title = \"It", "name = \"It")}, "unknown key `name`"),
])
def test_a_wrong_change_of_only_the_map_is_refused(repo, files, text):
    write(repo, files)
    code, out = tool(repo, "check")
    assert code == 1 and text in out and "needs nothing" not in out


def test_a_deleted_part_is_refused(repo):
    (repo / STEPS).unlink()
    assert tool(repo, "check")[0] == 1


def test_a_problem_from_before_this_branch_does_not_stop_it(repo):
    git(repo, "checkout", "-q", "main")
    change(repo, "def pick", "def choose")
    commit(repo, "another PR")
    git(repo, "checkout", "-q", "-B", "work")
    write(repo, {"README.md": "x"})
    assert tool(repo, "check")[0] == 0


def test_ci_compares_the_merge_with_its_base(repo):
    change(repo, "return 1", "return 3")
    commit(repo, f"A new limit\n\nMap-ok: {WAVE} only a limit changed")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge", "work")
    assert tool(repo, "check", "--ci")[0] == 0
    git(repo, "commit", "-q", "--allow-empty", "-m", "x")
    git(repo, "checkout", "-q", "-b", "two")
    change(repo, "return 3", "return 4")
    commit(repo, "no reason")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge", "two")
    code, text = tool(repo, "check", "--ci")
    assert code == 1 and "::error title=shipit map::" in text


def test_the_page_is_made_also_with_an_error(repo):
    change(repo, "def pick", "def choose")
    change(repo, "At the start.", "</script><b>", ENTRY)
    assert tool(repo, "build", "out.html")[0] == 0
    page = (repo / "out.html").read_text()
    assert page.count("</script>") == 1  # no text of an entry can end the script
    data = json.loads(re.search(r"const MAP = (.*);</script>", page)[1])
    assert data["files"][WAVE]["entry"]["when"] == "</script><b>"
    assert len(data["errors"]) == 1 and data["home"] == {"home/home.py": {"doc": "", "uses": [WAVE]}}


def test_the_real_page_has_each_source():
    sys.path.insert(0, str(MAP))
    import shipit_map
    data = shipit_map.page_data()
    assert set(data["files"]) == set(shipit_map.sources())
    assert {"skills/shipit/build.py", "skills/shipit/provider_claude.py"} <= set(data["files"])
    assert "skills/shipit/build.py" in data["files"]["skills/shipit/wave.py"]["starts"]
