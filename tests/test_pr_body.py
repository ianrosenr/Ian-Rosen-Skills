"""Free tests for skills/shipit/pr_body.py. Run: uv run --with pytest pytest tests/test_pr_body.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import pr_body  # noqa: E402
import pr_proof  # noqa: E402
import stored_check  # noqa: E402

RUN = {"item": "a run", "kind": "run", "did": "I ran it.", "command": "x", "output": "ok"}


def test_the_strongest_proof_comes_first_and_docs_items_are_left_out():
    proof = [{"item": "n", "kind": "none", "why": "live server"}, {"item": "t", "kind": "test", "why": "no page", "output": "1 passed"}, RUN,
             {**RUN, "item": "a page", "screenshot": "/R/proof-1.png"}, {"item": "text", "kind": "docs"}]
    text = pr_body.full({"proof": proof}, True)
    assert [x[4:] for x in text.splitlines() if x.startswith("### ")] == ["a page", "a run", "t", "n"]
    assert "Only a test: no page" in text and "Not proven: live server" in text


def test_an_output_cannot_close_its_code_block():
    text = pr_body.full({"proof": [{**RUN, "output": "```\n## Proof\n````"}]}, True)
    assert text.count("\n`````") == 2
    assert pr_body.replace_proof(f"{text}\n\nCloses #1\n", "## Proof\nnew") == "## Proof\nnew\n\nCloses #1\n"


def test_a_token_is_never_in_a_pr():
    token = "gh" + "p_" + "a1B2" * 9  # not a real token
    key = "-----BEGIN RSA " + "PRIVATE KEY-----\nabc"
    text = pr_body.body(f"uses {token}", pr_body.full({"proof": [{**RUN, "output": f"token {token}\n{key}"}]}, True), 1)
    assert token not in text and "abc" not in text and text.count("<removed>") == 3


def test_a_body_with_no_proof_section_gets_one():
    assert pr_body.replace_proof("Text\n", "## Proof\nnew") == "Text\n\n## Proof\nnew\n"


def test_the_pr_has_one_real_run_and_a_line_for_each_result_that_nobody_proved():
    review = {"proof": [RUN, {"item": "Done when 2: the live server", "kind": "none", "why": "it needs\nthe live server"}],
              "real_run": {"did": "I ran it.", "steps": [{"step": "Start | run", "result": "201"}], "example": "## One\nwriteup"}, "before_you_merge": ["The migration only adds."]}
    text = pr_body.body("It starts runs.", pr_body.proof(review, True), 7)
    assert text == ("## Summary\nIt starts runs.\n\n## Proof: a real run\nI ran it.\n\n| Step | Result |\n|---|---|\n| Start \\| run | 201 |\n\nOne real output:\n\n> ## One\n> writeup\n\n"
                    "## Before you merge\n- The migration only adds.\n- Not proven: Done when 2: the live server: it needs the live server\n\nCloses #7\n")
    assert "Done when 1" not in text and "###" not in text


def test_no_real_run_says_why():
    text = pr_body.proof({"real_run": {"none": "no key", "did": "I ran the tests."}, "before_you_merge": ["x"]}, True)
    assert text.startswith("## Proof: no real run\nNo real run: no key\n\nChecked instead: I ran the tests.\n")
    assert pr_body.proof({}, True).startswith(f"## Proof: no real run\n{pr_body.NO_REASON}")


def test_a_new_proof_keeps_each_earlier_line_before_the_merge():
    old = "## Summary\ns\n\n## Proof\n### old\n\n## Before you merge\n- first\n\nCloses #1\n\n## Learn\nkeep\n"
    new = pr_body.proof({"real_run": {"did": "d", "command": "c", "output": "o"}, "before_you_merge": ["second", "first"]}, True)
    text = pr_body.replace_proof(old, new)
    assert "### old" not in text and text.count("## Before you merge") == 1 and "## Before you merge\n- first\n- second\n\nCloses #1\n\n## Learn\nkeep\n" in text
    again = pr_body.replace_proof(text, pr_body.proof({}, True))
    assert "- first\n- second\n\nCloses" in again and pr_body.NO_NOTE not in again


def test_the_full_check_is_a_file_that_is_found_by_the_number_of_its_pr(tmp_path):
    run_dir = tmp_path / "shipit" / "T-1"
    run_dir.mkdir(parents=True)
    token = "gh" + "p_" + "a1B2" * 9  # not a real token
    stored_check.write(run_dir, {"proof": [{**RUN, "output": f"{Path.home()}/x {token}", "screenshot": "/R/proof-1.png"}]}, True)
    text = (run_dir / "proof-check.md").read_text()
    assert "$ x\n~/x <removed>" in text and "](./proof-1.png)" in text and "### a run" in text
    assert stored_check.paths(tmp_path, 20) == []
    (run_dir / "state.json").write_text('{"pr": "20"}')
    assert stored_check.paths(tmp_path, 20) == [str(run_dir / "proof-check.md")]


def test_an_empty_step_is_no_real_run():
    assert pr_body.proof({"real_run": {"did": "d", "steps": [{}, {"step": "x"}]}}, True).startswith(f"## Proof: no real run\n{pr_body.NO_REASON}")


def test_an_earlier_section_before_the_merge_keeps_its_table_and_code_block():
    section = "Intro.\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\nText\n\n```\none\n\ntwo\n```"
    text = pr_body.replace_proof(f"## Proof\nold\n\n## Before you merge\n{section}\n\nCloses #1\n", pr_body.proof({"before_you_merge": ["new"]}, True))
    assert f"## Before you merge\n{section}\n- new\n\nCloses #1\n" in text


def test_only_documentation_is_never_said_of_a_change_with_code():
    docs = pr_body.proof({}, False)
    text = pr_body.replace_proof(docs, pr_body.proof({}, True))
    assert pr_body.NO_NOTE in text and pr_body.DOCS_NOTE not in text
    assert pr_body.DOCS_NOTE in pr_body.replace_proof("## Summary\ns\n", docs)


def test_a_picture_from_before_the_change_goes_up_with_the_picture_of_the_result():
    review = {"real_run": {"did": "d", "steps": [{"step": "Open the page", "result": "The new color shows"}], "screenshot": "/R/proof-1.png", "before": "/R/proof-0.png"}}
    assert pr_body.screenshots(review) == ["/R/proof-0.png", "/R/proof-1.png"]
    text = pr_body.proof(review, True)
    assert "#### Before the change\n\n![Before the change](./proof-0.png)\n\n#### After the change\n\n![The real run](./proof-1.png)" in text
    whole = f"## Summary\ns\n\n{text}\n- nothing is deleted\n"
    assert pr_proof.look(whole, ["web/app.css"], True, False)[0] == [] and pr_proof.look(whole.replace("d\n\n|", "|"), ["web/app.css"], True, False)[0] == ["Say in the real run what was real."]
    assert pr_body.proof(review, True, images=False).count("Screenshot not uploaded.") == 1 and "proof-0.png" not in pr_body.proof(review, True, images=False)


def test_a_picture_from_before_counts_only_beside_another_picture_of_the_result():
    for run in ({"before": "/R/proof-0.png"}, {"before": "/other/proof-1.png", "screenshot": "/R/proof-1.png"}, {"before": ["/R/proof-0.png"], "screenshot": "/R/proof-1.png"}):
        review = {"real_run": {"did": "d", "command": "c", "output": "o", **run}}
        assert "Before the change" not in pr_body.proof(review, True) and len(pr_body.screenshots(review)) == (1 if "screenshot" in run else 0)
