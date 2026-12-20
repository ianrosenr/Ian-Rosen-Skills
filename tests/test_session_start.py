"""Free tests for the Start command of grill, architecture and ready: it gets the newest main and keeps the edits of plan.md that are not committed.
Run: uv run --with pytest pytest -q tests/test_session_start.py"""
import re
import subprocess
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "skills"
COMMAND = "git checkout main && git fetch && git merge --ff-only --autostash origin/main"
CONFLICTS = "git diff --name-only --diff-filter=U"
LINES = ["### Chunk 1: A | status: ready", "- [ ] T-1: a", "", "- [ ] T-2: b", "", "### Chunk 2: B | status: draft", "- E-1: what?", "- [ ] Grill session", ""]


def sh(cwd, text, ok=True):
    r = subprocess.run(text, shell=True, cwd=cwd, capture_output=True, text=True)
    assert not ok or r.returncode == 0, r.stderr
    return r


@pytest.fixture
def repos(tmp_path):
    """`app`: the folder of the owner. `gh`: a clone that plays a merge on GitHub."""
    sh(tmp_path, "git init -q --bare -b main r.git && git clone -q r.git gh 2>/dev/null")
    (tmp_path / "gh" / "plan.md").write_text("\n".join(LINES))
    for name in ("gh",):
        sh(tmp_path / name, "git config user.name t && git config user.email t@t && git checkout -q -B main && git add . && git commit -qm plan && git push -q -u origin main")
    sh(tmp_path, "git clone -q r.git app && cd app && git config user.name t && git config user.email t@t")
    return tmp_path / "app", tmp_path / "gh"


def merge_on_github(gh):
    (gh / "plan.md").write_text((gh / "plan.md").read_text().replace("- [ ] T-1", "- [x] T-1"))
    sh(gh, "git commit -qam 'T-1' && git push -q")


@pytest.mark.parametrize("skill", ["grill", "architecture", "ready"])
def test_each_skill_has_the_tested_command(skill):
    text = (SKILLS / skill / "SKILL.md").read_text()
    assert COMMAND in text and CONFLICTS in text and not re.search(r"git stash (pop|-u)", text)


def test_answers_that_are_not_committed_stay_after_a_merge(repos):
    app, gh = repos
    (app / "plan.md").write_text((app / "plan.md").read_text().replace("- E-1: what?", "- [ ] T-3: my answer"))
    merge_on_github(gh)
    sh(app, COMMAND)
    text = (app / "plan.md").read_text()
    assert "- [x] T-1" in text and "my answer" in text and not sh(app, CONFLICTS).stdout


def test_a_conflict_is_seen_and_the_answers_are_in_the_stash(repos):
    app, gh = repos
    (app / "plan.md").write_text((app / "plan.md").read_text().replace("- [ ] T-1: a", "- [ ] T-1: my other text"))
    merge_on_github(gh)
    sh(app, COMMAND, ok=False)
    assert sh(app, CONFLICTS).stdout.strip() == "plan.md" and "my other text" in sh(app, "git stash show -p").stdout


def test_a_fetch_that_fails_changes_nothing(repos):
    app, _ = repos
    (app / "plan.md").write_text("my answer")
    sh(app, "git remote set-url origin /nowhere")
    assert sh(app, COMMAND, ok=False).returncode and (app / "plan.md").read_text() == "my answer" and not sh(app, "git stash list").stdout
