"""Free unit tests: the scripts read a plan.md with versions, and an old one without them. Run: uv run --with pytest pytest tests/test_plan_versions.py"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
from ahead import draft_chunks, owner_tasks, problems  # noqa: E402
from plan_input import find  # noqa: E402
from plan_md import check_items, find_wave, parse_plan, plan_checks, plan_landed  # noqa: E402
from waves_html import item_facts, plan_waves, render  # noqa: E402

# Chunk 7 is newer than chunk 3 and comes before it: the order of the file counts, not the number.
WITH_VERSIONS = """# App

## Chunks
- Version 1: I open the app on my server and log in.
- Version 2: I get ideas from real posts.
- Version 3: a broken disk loses no data.

### Chunk 1: Server | status: ready | version: 1
- [x] Grill session (`/irs:grill chunk 1`)
- [x] Architecture session (`/irs:architecture chunk 1`)

- [x] T-1: Skeleton: a | done: b (folders: src/) (after: none)

- [ ] T-2: Deploy: a | done: b (folders: deploy/) (after: T-1)

### Chunk 7: Ideas | status: ready | version: 2 | repo: writer
- [ ] T-9: Idea list: a | done: b (after: T-2)

### Chunk 3: Backup | status: draft | version: 3
Questions (for this chunk's sessions; none left before /irs:ready):
- E-1: how long to keep a copy

- [x] Grill session (`/irs:grill chunk 3`)
- [ ] Architecture session (`/irs:architecture chunk 3`)
- [ ] T-3: Make the bucket (owner task): a | done: b (after: T-1)

- [ ] T-4: Copy the database: a | done: b (rests on T-2: the server has a disk)
"""
OLD = re.sub(r" \| version: \d+|(?m:^- Version .*\n)", "", WITH_VERSIONS)
NONE = OLD.replace("## Chunks\n", "## Chunks\n- Versions: none (2026-12-28, the user's choice)\n")

both = pytest.mark.parametrize("plan", [WITH_VERSIONS, OLD, NONE], ids=["versions", "old", "none"])


def test_the_old_plan_of_this_test_has_no_versions():
    assert "ersion" in WITH_VERSIONS and "ersion" not in OLD


@both
def test_chunks_keep_their_status_repo_and_items(plan):
    got = [(c["n"], c["status"], c["repo"], [i["id"] for i in c["items"]]) for c in parse_plan(plan)]
    assert got == [(1, "ready", None, ["T-1", "T-2"]), (7, "ready", "writer", ["T-9"]), (3, "draft", None, ["T-3", "T-4"])]


@both
def test_an_item_with_no_mark_waits_for_the_item_above_it(plan):
    assert find(plan, "T-4")[1]["deps"] == ["T-3"]


@both
def test_the_wave_builds_ready_chunks_in_the_order_of_the_file(plan):
    assert find_wave(parse_plan(plan))[0] == ["T-2"]
    assert find_wave(parse_plan(check_items(plan, ["T-2"])))[0] == ["T-9"]


@both
def test_the_last_check_closes_the_chunk_and_changes_nothing_else(plan):
    after = check_items(plan, ["T-2"])
    assert after == plan.replace("- [ ] T-2", "- [x] T-2").replace("Server | status: ready", "Server | status: done")
    assert plan_checks(plan, after) == {"T-2"}
    assert plan_landed(plan, 7) and not plan_landed(plan, 3)


@both
def test_the_next_session_and_the_problems_of_the_marks(plan):
    assert [(c["n"], c["name"], c["next"], c["questions"]) for c in draft_chunks(plan)] == [(3, "Backup", "architecture", 1)]
    assert owner_tasks(plan.replace("status: draft", "status: ready"))[0]["id"] == "T-3"
    assert problems(plan) == ["T-4 rests on T-2, but it is not after T-2. It can build before T-2 exists."]


@both
def test_the_waves_page_shows_the_name_of_the_chunk_only(plan):
    assert plan_waves(parse_plan(plan)) == ([["T-2", "T-3"], ["T-9", "T-4"]], [])
    assert item_facts(plan)["T-9"]["chunk_name"] == "Ideas"
    assert "Chunk 7<small>Ideas · ready</small>" in render(plan)
