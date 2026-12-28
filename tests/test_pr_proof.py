"""Free tests for skills/shipit/pr_proof.py and the check `proof`. Run: uv run --with pytest pytest tests/test_pr_proof.py"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "shipit" / "pr_proof.py"
sys.path.insert(0, str(SCRIPT.parent))
import pr_body  # noqa: E402
import pr_proof  # noqa: E402

RUN = {"item": "The list shows the count", "kind": "run", "did": "I ran it and saw 3.", "command": "app list", "output": "3 items"}
TEST = {"item": "A wrong name gives an error", "kind": "test", "did": "I ran the test.", "why": "the service is paid", "command": "pytest -q -k wrong", "output": "1 passed"}
NONE = {"item": "The live server", "kind": "none", "why": "it needs the live server"}
CODE = ["app.py"]


def text(*proof):
    return f"## What changes\nA count.\n\n{pr_body.proof({'proof': list(proof)}, True)}\n\n## Limits\nnone\n"


def missing(body, files=CODE, page=False, live=True):
    return pr_proof.look(body, files, page, live)[0]


def test_the_text_that_shipit_writes_passes():
    assert pr_proof.look(text(RUN, TEST, NONE), CODE, False) == ([], ["The live server: it needs the live server"], 2)


def test_a_web_editor_changes_the_line_ends_and_the_proof_still_passes():
    assert missing(text(RUN, TEST).replace("\n", "\r\n")) == []


@pytest.mark.parametrize("body, problem", [
    ("", "no section `## Proof`"),
    ("## Tests\n80 passed", "no section `## Proof`"),
    ("```\n" + text(RUN) + "\n```", "no section `## Proof`"),
    (f"<!--\n{text(RUN)}\n-->", "no section `## Proof`"),
    ("## Proof\n\n## Limits\nnone", "has no result"),
    ("## Proof\nIt works. I tested it.", "has no result"),
    (f"## Proof\n{pr_body.FALLBACK}", "has no result"),
    (f"## Proof\n{pr_body.ONLY_DOCS}", "these files need proof: app.py"),
    ("## Proof\n### A\nI ran it.", "give the command"),
    ("## Proof\n### A\nI ran it.\n```\n3 items\n```", "give the command"),
    ("## Proof\n### A\nI ran it.\n```\n$ app list\n```", "give the real output"),
    ("## Proof\n### A\n```\n$ app list\n3 items\n```", "say what you did"),
    (text({**TEST, "why": ""}), "why no real use was possible"),
    (text({**TEST, "kind": "run", "why": ""}), "the command runs tests"),
    (text(RUN, {**NONE, "why": ""}), "The live server: say after `Not proven:` why not"),
    (text(NONE), "No result is proven"),
    (text(RUN).replace("3 items", "/Users/" + "someone/x"), "private path"),
    (text(RUN) + "\ngh" + "p_" + "a1B2" * 9, "token or a key"),
])
def test_a_pr_with_no_good_proof_fails_and_says_why(body, problem):
    assert problem in "\n".join(missing(body))


def test_a_change_of_only_documentation_says_so():
    docs = ["README.md", "docs/home.md", "rules/README.md"]
    assert missing(f"## Proof\n{pr_body.ONLY_DOCS}", docs) == [] == missing(text(RUN), docs)
    assert pr_body.ONLY_DOCS in missing("A better text.", docs)[0] and pr_body.ONLY_DOCS in missing("## Proof\n", docs)[0]


@pytest.mark.parametrize("file", ["rules/modes/home-work.md", "skills/grill/SKILL.md", "CLAUDE.md", "tests/test_a.py", ".github/workflows/proof.yml"])
def test_a_text_for_agents_and_a_test_are_not_documentation(file):
    assert file in missing(f"## Proof\n{pr_body.ONLY_DOCS}", ["README.md", file])[0]


def test_a_change_of_a_page_needs_a_picture_that_is_on_github():
    assert "Add a picture" in missing(text(RUN), page=True)[0]
    assert missing(text({**RUN, "why": "the change is only the speed"}), page=True) == []
    shown = text({**RUN, "screenshot": "/r/proof-1.png"})
    assert missing(shown, page=True, live=False) == [] and "only a path" in missing(shown, page=True)[0]
    assert missing(shown.replace("./proof-1.png", "https://github.com/user-attachments/assets/1"), page=True) == []
    assert "Add a picture" in missing(text({**RUN, "screenshot": "/r/p.png"}).replace("![The list shows the count](./p.png)", "Screenshot not uploaded."), page=True)[0]


# ---------------------------------------------------------------- the command, in a real git repo


def git(cwd, *words):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *words], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    """HEAD is the merge of a PR into main, as in the check on GitHub. Main got another file after the PR started."""
    wt = tmp_path / "repo"
    wt.mkdir()
    git(wt, "init", "-q", "-b", "main")
    git(wt, "commit", "-q", "--allow-empty", "-m", "a")
    git(wt, "switch", "-q", "-c", "pr")
    (wt / "README.md").write_text("a")
    git(wt, "add", ".")
    git(wt, "commit", "-q", "-m", "docs")
    git(wt, "switch", "-q", "main")
    (wt / "app.py").write_text("a")
    git(wt, "add", ".")
    git(wt, "commit", "-q", "-m", "other work")
    git(wt, "update-ref", "refs/remotes/origin/main", "main")
    git(wt, "merge", "-q", "--no-ff", "-m", "merge", "pr")
    return wt


def change_code(repo):
    git(repo, "switch", "-q", "pr")
    (repo / "b.py").write_text("b")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "code")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge", "pr")


def call(repo, *words, body=None):
    event = repo.parent / "event.json"
    event.write_text(json.dumps({"pull_request": {"body": body}}))
    r = subprocess.run([sys.executable, str(SCRIPT), *words], cwd=repo, capture_output=True, text=True, env={**os.environ, "GITHUB_EVENT_PATH": str(event)})
    return r.returncode, r.stdout + r.stderr


def test_the_check_on_github_sees_only_the_files_of_the_pr(repo):
    assert call(repo, "ci", body=f"## Proof\n{pr_body.ONLY_DOCS}") == (0, "Only documentation changed: no proof is needed.\n")
    change_code(repo)
    code, out = call(repo, "ci", body=None)
    assert code == 1 and out.startswith("::error title=Proof::The text has no section `## Proof`.")
    code, out = call(repo, "ci", body=text(RUN, NONE))
    assert code == 0 and "::warning title=Not proven::The live server" in out and "1 proven, 1 not proven" in out


def test_shell_characters_and_commands_in_the_text_of_a_pr_are_only_data(repo):
    change_code(repo)
    evil = "$(touch hacked) `touch hacked`; touch hacked\r::add-mask::x ${{ secrets.X }} '\""
    code, out = call(repo, "ci", body=text({**RUN, "item": evil, "output": evil}, {**NONE, "item": evil}))
    assert code == 0 and not (repo / "hacked").exists()
    assert not [x for x in out.splitlines() if x.startswith("::add-mask")]
    code, out = call(repo, "ci", body=f"## Proof\n### {evil}\n")
    assert code == 1 and not (repo / "hacked").exists() and not [x for x in out.splitlines() if x.startswith("::add-mask")]


def test_write_puts_the_proof_in_the_text_and_checks_it(repo, tmp_path):
    change_code(repo)
    git(repo, "reset", "-q", "--hard", "pr")
    body, proof = tmp_path / "text.md", tmp_path / "proof.json"
    body.write_text("## What changes\nA count.\n")
    proof.write_text(json.dumps({"proof": [{**RUN, "output": f"{Path.home()}/x: 3"}]}))
    assert call(repo, "write", str(body), str(proof))[0] == 0
    assert body.read_text() == "## What changes\nA count.\n\n## Proof\n\n### The list shows the count\n\nI ran it and saw 3.\n\n```\n$ app list\n~/x: 3\n```\n"
    proof.write_text(json.dumps({"proof": [{**RUN, "command": "app \\\n  list", "output": ""}]}))
    code, out = call(repo, "write", str(body), str(proof))
    assert code == 1 and "`output` is empty" in out and body.read_text().count("## Proof") == 1
    code, out = call(repo, "write", str(body))
    assert code == 1 and "these files need proof: b.py" in out


@pytest.mark.parametrize("branch, remote", [("master", "refs/remotes/origin/master"), ("trunk", None)])
def test_write_finds_the_base_branch_of_a_repo_with_no_origin_main(tmp_path, branch, remote):
    wt, work = tmp_path / "repo", tmp_path / "work"
    wt.mkdir()
    git(wt, "init", "-q", "-b", branch)
    git(wt, "commit", "-q", "--allow-empty", "-m", "a")
    if remote:
        git(wt, "update-ref", remote, branch)
    git(wt, "worktree", "add", "-q", "-b", "work", str(work))  # as the folder of a work chat
    (work / "app.py").write_text("a")
    git(work, "add", ".")
    git(work, "commit", "-q", "-m", "code")
    body, proof = tmp_path / "text.md", tmp_path / "proof.json"
    body.write_text("A count.\n")
    proof.write_text(json.dumps({"proof": [RUN]}))
    code, out = call(work, "write", str(body), str(proof))
    assert code == 0 and "1 proven" in out and "## Proof" in body.read_text()
    code, out = call(work, "write", str(body))
    assert code == 1 and "these files need proof: app.py" in out


def test_the_form_shows_in_a_folder_with_no_git(tmp_path):
    code, out = call(tmp_path, "help")
    assert code == 2 and "proof.json has one entry" in out


def test_the_workflow_reads_only_and_puts_no_text_of_a_pr_in_a_command():
    flow = (ROOT / ".github" / "workflows" / "proof.yml").read_text()
    assert "edited" in flow and "permissions:\n  contents: read\n\n" in flow and "secrets." not in flow and "pull_request_target" not in flow
    assert [x for x in flow.splitlines() if "${{" in x] == ["  group: proof-${{ github.event.pull_request.number }}"]
