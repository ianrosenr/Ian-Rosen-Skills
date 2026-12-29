"""Free unit tests for skills/shipit/cost.py. Run: uv run --with pytest pytest tests/test_cost.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import pytest  # noqa: E402
from cost import classify, find_transcript, listed_paths  # noqa: E402


def test_notes_after_the_json_do_not_stop_the_run(tmp_path):
    (tmp_path / "IMPLEMENTME.md").write_text("- touch: `src/a.py` (edit): x\n")
    (tmp_path / "review-2.json").write_text(
        '\n{"read": ["src/caller.py"]}\n\nNotes: all checks passed.\n'
    )
    paths = listed_paths(tmp_path / "IMPLEMENTME.md", tmp_path, "review-2")
    assert {"src/a.py", "src/caller.py", "src/README.md"} <= paths


def test_a_file_path_is_used_as_it_is(tmp_path):
    f = tmp_path / "t.jsonl"
    f.write_text("")
    assert find_transcript(str(f), tmp_path / "none") == f


def test_an_agent_id_finds_its_transcript(tmp_path):
    f = tmp_path / "-Users-x-repo" / "session-1" / "subagents" / "agent-a1b2c3.jsonl"
    f.parent.mkdir(parents=True)
    f.write_text("")
    assert find_transcript("a1b2c3", tmp_path) == f


def test_an_unknown_agent_id_stops_with_a_message(tmp_path):
    with pytest.raises(SystemExit) as e:
        find_transcript("nope", tmp_path)
    assert "agent-nope.jsonl" in str(e.value)


def test_a_step_name_leaves_out_the_first_cd():
    long_path = "/Users/x/Projects/some-long-repo-name-worktrees/T-12"
    what, tag = classify("Bash", {"command": f"cd {long_path}; git diff abc...HEAD"}, False, 9000, set(), set())
    assert what == "Bash git diff abc...HEAD"
    assert tag == "long output"
    what, _ = classify("Bash", {"command": f"cd {long_path}/web && ls . && cat src/a.ts"}, False, 10, set(), set())
    assert what == "Bash ls . && cat src/a.ts"


def test_a_step_name_with_no_cd_does_not_change():
    what, _ = classify("Bash", {"command": "B=abc123; git  diff $B...HEAD"}, False, 10, set(), set())
    assert what == "Bash B=abc123; git diff $B...HEAD"


def test_a_newline_ends_the_first_cd():
    what, _ = classify("Bash", {"command": "cd /x/wt\ngit diff abc...HEAD; echo done"}, False, 10, set(), set())
    assert what == "Bash git diff abc...HEAD; echo done"
    what, _ = classify("Bash", {"command": "cd /x/wt\nnpm run build"}, False, 10, set(), set())
    assert what == "Bash npm run build"


def test_a_pipe_in_a_step_name_does_not_break_the_table_row():
    what, _ = classify("Bash", {"command": "cd /x/wt && git diff abc...HEAD | head -400"}, False, 10, set(), set())
    assert what == "Bash git diff abc...HEAD \\| head -400"
    what, _ = classify("Bash", {"command": "a" * 69 + "|b"}, False, 10, set(), set())
    assert what == "Bash " + "a" * 69 + "\\|"
