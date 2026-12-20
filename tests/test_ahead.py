"""Free tests for skills/shipit/ahead.py. Run: uv run --with pytest pytest -q tests/test_ahead.py"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
from ahead import draft_chunks, owner_tasks, problems, report  # noqa: E402

PLAN = """# App

### In force
| Area | Decision | In short | Replaces / amends |
|---|---|---|---|
| Stack | D-1, D-2 | Python | none |
| Data | D-7 | SQLite | replaces D-3 |

## Chunks
Item order and waves: `(after: T-a, T-b)` at the end of an item line names the items it needs.

### Chunk 3: Feeds | status: done
The feeds exist.
- [x] T-9: Feed list

### Chunk 4: Collect | status: ready
- [x] Grill session (`/irs:grill chunk 4`)
- [x] Architecture session (`/irs:architecture chunk 4`)
- [x] T-11: Store: a | done: b (after: none)

- [ ] T-12: Topic id: the API returns the topic id | done: a call shows it (after: T-11)

### Chunk 5: Ideas | status: draft
Makes ideas.

Questions (for this chunk's sessions; none left before /irs:ready):
- E-7: which topics get ideas?
- E-8 (waits for T-12): how long is the answer?

- [x] Grill session (`/irs:grill chunk 5`)
- [ ] Architecture session (`/irs:architecture chunk 5`)
- [ ] T-20: Idea list: ideas for one topic id | done: a call shows them (after: T-12) (rests on T-12: it returns the topic id (a number) in the JSON)

### Chunk 6: Publish | status: draft
- [ ] Grill session (`/irs:grill chunk 6`)
- [ ] Architecture session (`/irs:architecture chunk 6`)

### Chunk 7: Mail | status: draft
- [x] Grill session (`/irs:grill chunk 7`)
- [x] Architecture session (`/irs:architecture chunk 7`)

### Later
- E-99: not a chunk
"""


def test_each_draft_chunk_gets_its_next_session_and_its_open_questions():
    assert [(c["n"], c["name"], c["next"], c["questions"]) for c in draft_chunks(PLAN)] == [
        (5, "Ideas", "architecture", 2), (6, "Publish", "grill", 0), (7, "Mail", "ready", 0)]


def test_the_report_gives_the_command_that_starts_each_session():
    text = report(PLAN, Path("/work/my app"), Path("/skills/roles.py"))
    assert "- Chunk 5 (Ideas): next is /irs:architecture. 2 questions listed, and a session finds more. Start: cd '/work/my app' && python3 /skills/roles.py architecture 'chunk 5'" in text
    assert "/skills/roles.py grill 'chunk 6'" in text and "Problems" not in text
    assert "Chunk 7" not in text  # the next 2 only: a plan for a far chunk often changes
    assert "/skills/roles.py ready 'chunk 7'" in report(PLAN, Path("/w"), Path("/skills/roles.py"), chunk=7)


def test_one_chunk_only():
    text = report(PLAN, Path("/w"), Path("/r.py"), chunk=6)
    assert "Chunk 6" in text and "Chunk 5" not in text and "Chunk 7" not in text


def test_no_draft_chunk_and_an_old_plan_with_no_mark():
    old = PLAN.split("### Chunk 5")[0]
    assert report(old, Path("/w"), Path("/r.py")) == "No draft chunk: nothing to answer now." and problems(old) == []


def test_a_mark_is_safe_when_the_after_mark_names_the_same_item():
    assert problems(PLAN) == []
    no_mark = PLAN.replace("(after: T-12) (rests on", "(rests on")  # no after: mark = after the item above it in plan.md, here T-12
    assert problems(no_mark) == []


def test_a_mark_without_its_after_mark_is_a_problem():
    bad = PLAN.replace("(after: T-12) (rests on", "(after: none) (rests on")
    assert problems(bad) == ["T-20 rests on T-12, but it is not after T-12. It can build before T-12 exists."]
    assert problems(bad, chunk=6) == [] and "Problems:\n- T-20 rests on T-12" in report(bad, Path("/w"), Path("/r.py"))


def test_a_mark_on_an_item_that_was_removed_is_a_problem():
    gone = PLAN.replace("- [ ] T-12: Topic id: the API returns the topic id | done: a call shows it (after: T-11)\n", "")
    assert problems(gone) == ["T-20 rests on T-12, which is not in plan.md. Ask the question again."]


def test_a_mark_on_a_merged_item_asks_for_a_check_in_the_code():
    merged = PLAN.replace("- [ ] T-12:", "- [x] T-12:")
    ready = merged.replace("### Chunk 5: Ideas | status: draft", "### Chunk 5: Ideas | status: ready")
    assert problems(ready) == [] and problems(ready, chunk=5)  # the planning session of a ready item checks it; /irs:ready shows it
    assert problems(merged) == ["T-20 rests on T-12, and T-12 is merged. Check the fact in the code, then remove the mark."]
    assert problems(merged.replace("- [ ] T-20:", "- [x] T-20:")) == []  # the item itself is done: nothing to check


def test_a_chunk_with_both_sessions_done_and_a_question_left_goes_to_architecture():
    late = PLAN.replace("### Chunk 7: Mail | status: draft\n", "### Chunk 7: Mail | status: draft\n- E-9: which sender?\n- E-10 (answered): yes\n")
    assert draft_chunks(late)[2]["next"] == "architecture" and draft_chunks(late)[2]["questions"] == 1


def test_a_mark_on_a_decision_is_safe_while_it_is_in_force():
    for_d = lambda d: PLAN.replace("(rests on T-12: it returns", f"(rests on {d}: it returns")  # noqa: E731
    assert problems(for_d("D-2")) == [] and problems(for_d("D-7")) == []
    assert problems(for_d("D-3")) == ["T-20 rests on D-3, which is not in force any more. Ask the question again."]
    assert problems(for_d("collector D-74")) == []  # another repo: the planning session checks it


def test_owner_tasks_that_can_be_done_now():
    plan = PLAN.replace("### Chunk 5", "- [ ] T-14: Make the account (owner task): do x | done: y (after: T-11)\n\n- [ ] T-15: Add the key (owner task): do x | done: y (after: T-12)\n\n### Chunk 5")
    assert owner_tasks(plan) == ["T-14: Make the account (owner task): do x"]
    assert "- Owner task: T-14: Make the account" in report(plan, Path("/w"), Path("/r.py"))


@pytest.mark.parametrize("mark", ["(rests on T-12, T-99: f)", "(rests on T-12 and D-3: f)", "(Rests on T-12: f)", "(rests on T-12 - f)", "(rests on T-12 : f)", "( rests on T-12: f)", "(rests on the API: f)"])
def test_a_mark_in_another_form_is_a_problem(mark):
    found = problems(PLAN.replace("(rests on T-12: it returns the topic id (a number) in the JSON)", mark))
    assert len(found) == 1 and found[0].startswith("T-20 has a mark that cannot be read")


def test_two_marks_and_a_needed_item_two_steps_before_are_safe():
    plan = PLAN.replace("(rests on T-12:", "(rests on D-2: f) (rests on T-12:")
    assert problems(plan) == []
    far = PLAN.replace("### Chunk 6", "- [ ] T-21: Far: x | done: y (after: T-20) (rests on T-12: f)\n\n### Chunk 6")
    assert problems(far) == []


def test_a_chunk_with_an_open_plan_branch_waits_for_its_plan_pr():
    text = report(PLAN, Path("/w"), Path("/r.py"), branches=["plan-chunk-5"])
    assert "Chunk 5 (Ideas): its plan has a branch plan-chunk-5. Merge its plan PR first" in text and "architecture 'chunk 5'" not in text


def test_no_plan_gives_one_line(tmp_path):
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "skills" / "shipit" / "ahead.py")], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 1 and r.stderr.startswith("No plan.md in") and "Traceback" not in r.stderr
