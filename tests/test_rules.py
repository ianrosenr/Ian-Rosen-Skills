"""Free tests for rules/: the complete texts and the contracts. Run: uv run --with pytest pytest tests/test_rules.py"""
import json
import re
import sys
from html.parser import HTMLParser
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


PAGE = (ROOT / "skills" / "architecture" / "page" / "templates" / "index.html").read_text()


class Cards(HTMLParser):
    """The scripts, the navigation links and the question cards of a page."""

    def __init__(self, page):
        super().__init__()
        self.scripts, self.links, self.ids, self.cards, self.nav, self.card, self.face = [], [], [], [], False, None, None
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        self.scripts += [name for name in (tag, *a) if name == "script" or name.startswith("on")]
        self.ids.append(a.get("id"))
        self.nav |= tag == "nav"
        if self.nav and tag == "a":
            self.links.append(a.get("href"))
        if tag == "label" and "flip" in classes:
            self.card = {"control": False, "q": "", "a": ""}
            self.cards.append(self.card)
        elif self.card and tag == "input" and a.get("type") == "checkbox":
            self.card["control"] = True
        elif self.card and tag == "span":
            self.face = next((c for c in classes if c in ("q", "a")), self.face)

    def handle_endtag(self, tag):
        self.nav &= tag != "nav"
        if tag == "label":
            self.card = self.face = None

    def handle_data(self, data):
        if self.card and self.face:
            self.card[self.face] += data.strip()


def card_faults(page):
    p = Cards(page)
    faults = ["script"] * bool(p.scripts) + ["no navigation link"] * ("#cards" not in p.links) + ["no link target"] * ("cards" not in p.ids) + ["no cards"] * (not p.cards)
    return faults + [f"card {n}: no {part}" for n, card in enumerate(p.cards, 1) for part, there in card.items() if not there]


def test_the_page_template_has_question_cards_without_a_script():
    assert card_faults(PAGE) == [] and len(Cards(PAGE).cards) == 3


@pytest.mark.parametrize("old, new, fault", [
    ("</body>", "<script></script></body>", "script"),
    ("<body>", '<body onload="x()">', "script"),
    ('href="#cards"', 'href="#changes"', "no navigation link"),
    ('id="cards"', "", "no link target"),
    ('<input type="checkbox">', "", "card 1: no control"),
    ('<span class="q">', "<span>", "card 1: no q"),
    ('<span class="a">', "<span>", "card 1: no a"),
])
def test_the_card_check_finds_a_broken_template(old, new, fault):
    assert old in PAGE and fault in card_faults(PAGE.replace(old, new, 1))
