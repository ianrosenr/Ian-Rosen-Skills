"""Free tests: which items change a page, and which agents then get the UI texts. Run: uv run --with pytest pytest tests/test_page_files.py"""
import subprocess
import sys
from pathlib import Path

import pytest

from build_world import CLEAN, CODE, IMPLEMENTME, World, found, BUG

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "shipit"))
from contracts import MODES, rules_text  # noqa: E402
from page_files import changes_page  # noqa: E402


@pytest.fixture
def repo(tmp_path):
    def make(**files):
        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        for name, text in files.items():
            path = tmp_path / name.replace("__", "/").replace("_", ".")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
        return tmp_path
    return make


LIST = "# App\n## UI files\n- `app.js`: draws each screen\n- `ui/*`, `views/a.py`\n## Checks\n- `server/api.mjs`\n"


@pytest.mark.parametrize("files, there", [(["web/a.ts"], True), (["src/a.css"], True), (["docs/architecture/page.html"], False), (["src/web.py"], False), ([], False)])
def test_a_page_file_is_seen_from_its_name(repo, files, there):
    assert changes_page(repo(a_py=""), files) is there


@pytest.mark.parametrize("file, there", [("app.js", True), ("ui/deep/a.js", True), ("views/a.py", True), ("server/api.mjs", False), ("other.js", False), ("a.css", True)])
def test_the_list_of_the_repo_decides_about_other_files(repo, file, there):
    assert changes_page(repo(AGENTS_md=LIST, index_html=""), [file]) is there


def test_the_list_can_be_in_claude_md_when_there_is_no_agents_md(repo):
    assert not changes_page(repo(CLAUDE_md=LIST, index_html=""), ["other.js"])


def test_with_no_list_a_script_counts_only_in_a_repo_with_a_page(repo):
    app = repo(server__api_mjs="", docs__a_html="")
    assert not changes_page(app, ["server/api.mjs"])
    (app / "index.html").write_text("")
    subprocess.run(["git", "add", "."], cwd=app, check=True)
    assert changes_page(app, ["app.js"]) and not changes_page(app, ["a.py"])


def test_the_agent_gets_the_rules_of_the_skill():
    rules = (ROOT / "skills" / "ui" / "SKILL.md").read_text().split("\n## Rules\n", 1)[1].strip()
    assert "### Screens" in rules and rules in rules_text("implementer-build", ["implementer-ui"])


def given(call):
    return Path(call["args"][call["args"].index("--system-prompt-file") + 1]).read_text()


def test_a_planned_page_gives_the_ui_rules_to_the_implementer(tmp_path):
    w = World(tmp_path, {"impl-1": {**CODE, "files": {"src/a.html": "x\n"}}, "review-1": CLEAN})
    (w.app / "IMPLEMENTME.md").write_text(IMPLEMENTME.replace("src/a.py", "src/a.html"))
    assert w.build()["state"] == "pr", w.out
    build, review = w.calls()
    assert given(build) == rules_text("implementer-build", ["implementer-ui"]) and given(review) == rules_text("reviewer-round1", ["reviewer-ui"])


def test_a_page_that_the_plan_forgot_gives_the_ui_rules_to_the_fix(tmp_path):
    fix = {"files": {"src/a.py": "2\n"}, "answer": {"status": "done", "fixed": ["F-1"]}}
    w = World(tmp_path, {"impl-1": {**CODE, "files": {"src/a.py": "x\n", "src/a.css": "x\n"}}, "review-1": found(BUG), "impl-2": fix, "review-2": CLEAN})
    assert w.build()["result"] == "clean after round 2", w.out
    build, _, fixing, _ = w.calls()
    assert given(build) == rules_text("implementer-build") and given(fixing) == rules_text("implementer-fix", ["implementer-ui"])


def test_each_implementer_can_get_the_ui_rules():
    assert all("implementer-ui" in c["added"] for m, c in MODES.items() if m.startswith("implementer-"))
