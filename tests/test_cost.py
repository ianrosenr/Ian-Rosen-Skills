"""Free unit tests for skills/shipit/cost.py. Run: uv run --with pytest pytest tests/test_cost.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
from cost import listed_paths  # noqa: E402


def test_notes_after_the_json_do_not_stop_the_run(tmp_path):
    (tmp_path / "IMPLEMENTME.md").write_text("- touch: `src/a.py` (edit): x\n")
    (tmp_path / "review-2.json").write_text(
        '\n{"read": ["src/caller.py"]}\n\nNotes: all checks passed.\n'
    )
    paths = listed_paths(tmp_path / "IMPLEMENTME.md", tmp_path, "review-2")
    assert {"src/a.py", "src/caller.py", "src/README.md"} <= paths
