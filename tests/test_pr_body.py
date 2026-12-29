"""Free tests for skills/shipit/pr_body.py. Run: uv run --with pytest pytest tests/test_pr_body.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import pr_body  # noqa: E402
import pr_proof  # noqa: E402

RUN = {"item": "a run", "kind": "run", "did": "I ran it.", "command": "x", "output": "ok"}


def test_the_strongest_proof_comes_first_and_docs_items_are_left_out():
    proof = [{"item": "n", "kind": "none", "why": "live server"}, {"item": "t", "kind": "test", "why": "no page", "output": "1 passed"}, RUN,
             {**RUN, "item": "a page", "screenshot": "/R/proof-1.png"}, {"item": "text", "kind": "docs"}]
    text = pr_body.proof({"proof": proof}, True)
    assert [x[4:] for x in text.splitlines() if x.startswith("### ")] == ["a page", "a run", "t", "n"]
    assert "Only a test: no page" in text and "Not proven: live server" in text


def test_an_output_cannot_close_its_code_block():
    text = pr_body.proof({"proof": [{**RUN, "output": "```\n## Proof\n````"}]}, True)
    assert text.count("\n`````") == 2
    assert pr_body.replace_proof(f"{text}\n\nCloses #1\n", "## Proof\nnew") == "## Proof\nnew\n\nCloses #1\n"


def test_a_token_is_never_in_a_pr():
    token = "gh" + "p_" + "a1B2" * 9  # not a real token
    key = "-----BEGIN RSA " + "PRIVATE KEY-----\nabc"
    text = pr_body.body(f"uses {token}", pr_body.proof({"proof": [{**RUN, "output": f"token {token}\n{key}"}]}, True), 1)
    assert token not in text and "abc" not in text and text.count("<removed>") == 3


def test_a_body_with_no_proof_section_gets_one():
    assert pr_body.replace_proof("Text\n", "## Proof\nnew") == "Text\n\n## Proof\nnew\n"


def test_a_page_change_with_only_a_test_says_why_there_is_no_picture():
    review = {"proof": [{"item": "a page", "kind": "test", "why": "no browser", "did": "I ran the test.", "command": "pytest", "output": "1 passed"}]}
    text = pr_body.proof(review, True)
    assert "No picture: no browser" in text and pr_proof.look(text, ["home/web/a.js"], True)[0] == []
