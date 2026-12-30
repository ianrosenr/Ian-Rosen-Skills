"""Free tests for rules/: the complete texts and the contracts. Run: uv run --with pytest pytest tests/test_rules.py"""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "rules"
sys.path.insert(0, str(RULES))
import join  # noqa: E402

MODES = json.loads((RULES / "contracts.json").read_text())["modes"]
WITH_TEXT = {m: c for m, c in MODES.items() if c["rules"] != "skill"}


def test_the_complete_files_are_the_joined_sources():
    have = {p.name: p.read_text() for p in (RULES / "complete").glob("*.md")}
    want = join.complete()
    assert have.keys() == want.keys() and [n for n in want if have[n] != want[n]] == [], "run `python3 rules/join.py`"


def test_no_mark_is_left_and_each_part_is_used():
    assert not [n for n, text in join.complete().items() if "{{" in text]
    used = {name for folder in (*join.SOURCES, "parts") for p in (RULES / folder).glob("*.md") for name in join.MARK.findall(p.read_text())}
    assert used == {p.stem for p in (RULES / "parts").glob("*.md")}


def test_each_mode_has_a_contract_and_each_contract_a_text():
    assert set(WITH_TEXT) == {p.stem for p in (RULES / "modes").glob("*.md")}
    assert {a for c in MODES.values() for a in c.get("added", {})} == {p.stem for p in (RULES / "added").glob("*.md")}
    assert all((ROOT / "skills" / c["role"] / "SKILL.md").exists() for c in MODES.values() if c["rules"] == "skill")


@pytest.mark.parametrize("mode", WITH_TEXT)
def test_a_contract_is_complete(mode):
    c = MODES[mode]
    assert re.fullmatch(r"\d+\.\d+\.\d+", c["version"]) and c["level"] in ("strong", "standard") and c["why_tools"] and len(set(c["tools"])) == len(c["tools"])
    assert (c["start"] == "headless") == ("budget_usd" in c) == ("minutes" in c)


def test_nobody_answers_a_headless_agent_and_a_checker_changes_no_file():
    for mode, c in MODES.items():
        assert c["start"] == "typed" or "AskUserQuestion" not in c["tools"], mode
        if mode.startswith(("reviewer", "quick-check", "learn")):
            assert c["tools"] == ["Read", "Bash"], mode


@pytest.mark.parametrize("mode", WITH_TEXT)
def test_a_text_names_no_tool_that_the_agent_does_not_have(mode):
    texts = [RULES / "complete" / f"{name}.md" for name in (mode, *MODES[mode].get("added", {}))]
    named = {t for p in texts for t in ("AskUserQuestion", "WebSearch", "WebFetch") if t in p.read_text()} | {t for p in texts for t in re.findall(r"\b(?:the|with) (Read|Edit|Write) tool\b", p.read_text())}
    assert named <= set(MODES[mode]["tools"])


def test_a_work_chat_proposes_no_build_that_only_adds_proof():
    """work.py fails a build with no new change."""
    text = join.complete()["home-work.md"]
    assert "propose a build that proves it" not in text and "only when code or a test must change" in text


def test_a_work_reviewer_knows_that_a_skill_text_is_not_documentation():
    """pr_proof.py asks for proof of such a change."""
    assert "is not documentation. Never give it the kind `docs`" in join.complete()["reviewer-work.md"]


@pytest.mark.parametrize("mode", ["reviewer-round1", "reviewer-round1-docs", "reviewer-later", "reviewer-comments"])
def test_a_reviewer_puts_a_problem_that_is_not_a_bug_in_notes(mode):
    text = join.complete()[f"{mode}.md"]
    assert "unused code, extra code, a naming or structure point, and a slow or doubled test setup" in text
    assert "`not a bug: <file:line> <the problem>`. It starts no fix." in text
    assert 'This wins over a "-> finding" in the checklist, for these problems only.' in text
    assert "No findings is a valid result." in text
    assert "|naming|" not in text
    assert "report nothing that is not a defect" not in text
