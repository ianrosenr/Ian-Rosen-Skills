"""Free unit tests for skills/shipit/waves_html.py. Run: uv run --with pytest pytest tests/test_waves_html.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
from plan_md import parse_plan  # noqa: E402
from waves_html import item_facts, plan_waves, render, warnings  # noqa: E402

PLAN = """
### Chunk 1: Intake | status: ready
- [x] T-1: Skeleton: a | done: b (folders: src/) (after: none)

- [ ] T-2: Client: a | done: b (folders: src/intake/) (after: T-1)

### Chunk 2: Review UI | status: ready
- [ ] T-10: List screen: fake ideas from a seed | done: b (folders: src/ui/) (after: T-1)

- [ ] T-11: Swipe: a | done: b (folders: src/ui/) (after: T-1)

### Chunk 3: Ideas | status: draft
- [ ] T-20: Writer: a <b> | done: b (folders: src/ideas/)

- [ ] T-21: Real ideas on screen: a | done: b (after: T-10, T-20)
"""


def test_waves_follow_after_marks():
    waves, blocked = plan_waves(parse_plan(PLAN))
    assert waves == [["T-2", "T-10", "T-11"], ["T-20"], ["T-21"]]
    assert blocked == []


def test_task_with_no_mark_after_a_chunk_border_gets_a_warning():
    text = warnings(parse_plan(PLAN), item_facts(PLAN), *plan_waves(parse_plan(PLAN)))
    assert any(w.startswith("T-20 has no after: mark") for w in text)


def test_two_tasks_in_one_wave_on_one_folder_get_a_warning():
    text = warnings(parse_plan(PLAN), item_facts(PLAN), *plan_waves(parse_plan(PLAN)))
    assert any("T-10 and T-11 both change src/ui/" in w for w in text)


def test_unknown_dependency_never_starts():
    plan = PLAN.replace("(after: T-10, T-20)", "(after: T-99)")
    waves, blocked = plan_waves(parse_plan(plan))
    assert blocked == ["T-21"]
    assert any("T-99" in w for w in warnings(parse_plan(plan), item_facts(plan), waves, blocked))


def test_page_escapes_text_and_shows_notes():
    page = render(PLAN, "## Why\n- <script>")
    assert "&lt;script&gt;" in page and "<script>" not in page
    assert "fake" in page and "Never starts" not in page
