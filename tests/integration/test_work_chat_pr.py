"""A work chat that works on a PR of another branch holds it under "Working": real chats, builds and git, with false agents and a false gh.
Run: uv run --with-requirements tests/requirements.txt pytest tests/integration/test_work_chat_pr.py"""
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_builds import chat, ended  # noqa: E402,F401  (fixture)
from test_home import h, lists, needs_node, other_pr, rests, show, skills, stops, until, w, works_on  # noqa: E402,F401  (fixtures)
from test_work import TASK  # noqa: E402

import work_pr  # noqa: E402
from home_world import URL  # noqa: E402
from test_layout import chrome  # noqa: E402,F401 (fixture)


def work_on_pr(h, tmp_path, name, number):
    """A work chat on its own branch, whose instructions name the PR of another branch."""
    folder = tmp_path / name
    subprocess.run(["git", "init", "-q", str(folder)], check=True)
    chat = h.chats.add(f"app:{name}", f"Chat {name}", folder, "home-work", repo="app")
    run = work_pr.run_dir(folder)
    run.mkdir(parents=True)
    (run / "instructions.md").write_text(f"# Fix\npr: {number}\n")
    return chat


@needs_node
def test_a_pr_is_under_working_until_no_work_chat_of_another_branch_works_on_it(h, tmp_path):
    first, second = (work_on_pr(h, tmp_path, name, 7) for name in ("work-a", "work-b"))
    ready = {"PRs": ["app:T-1"], "Questions": ["app:T-2"], "Tasks": ["app:T-3"], "Working": []}
    rest = {"Questions": ["app:T-2"], "Tasks": ["app:T-3"]}
    assert lists(h, with_working=True) == ready  # an idle chat does not keep it
    works_on(h, first)
    assert lists(h, with_working=True) == {**rest, "Working": ["app:T-1"]}  # one row for the PR and its chat
    assert f"  works: app:T-1 Login page [PR] {URL} the chat {first} works on it" in h.agent("state", []).splitlines()
    works_on(h, second)
    stops(h, first)
    assert lists(h, with_working=True) == {**rest, "Working": ["app:T-1"]}
    stops(h, second)
    assert lists(h, with_working=True) == ready
    h.post("send", {"chat": first, "text": "PROPOSE"})
    rests(h, first)
    assert lists(h, with_working=True) == {"Questions": ["app:T-1", "app:T-2"], "Tasks": ["app:T-3"], "Working": []}


def test_the_row_of_the_pr_gives_the_name_of_the_chat_that_works_on_it(h, tmp_path, chrome):
    from playwright.sync_api import expect  # here: the other tests of this file run without playwright

    chat_id = work_on_pr(h, tmp_path, "work-a", 7)
    works_on(h, chat_id)
    h.look()
    context = chrome.new_context(viewport={"width": 1400, "height": 900})
    try:
        page = context.new_page()
        page.goto(h.enter())
        row = page.get_by_role("button").filter(has_text="Login page")
        expect(row).to_contain_text("the chat “Chat work-a” works on it")
        stops(h, chat_id)
        expect(row).not_to_contain_text("Chat work-a")
    finally:
        context.close()


def test_a_work_chat_that_works_blocks_a_correction_of_its_pr_of_another_branch(h, tmp_path):
    chat_id = work_on_pr(h, tmp_path, "work-a", 20)
    pr = other_pr(20, "a-branch-of-nobody")  # no card: a correction can decide before the PR has one

    def used():
        return [h.conflicts.used(h.repos["app"], [], pr, chats, set()) for chats in (h.busy_chats(), h.working_chats())]

    assert used() == [False, False]
    works_on(h, chat_id)
    assert used() == [True, True]
    stops(h, chat_id)
    assert used() == [False, False]


def test_a_work_chat_whose_worktree_git_cannot_read_does_not_stop_the_list(h, tmp_path):
    chat_id = work_on_pr(h, tmp_path, "work-a", 7)
    works_on(h, chat_id)
    folder = tmp_path / "work-a"
    shutil.rmtree(folder / ".git")
    (folder / ".git").write_text(f"gitdir: {tmp_path / 'gone'}\n")  # as after a move of the main folder of the repo
    work_pr.run_dir.cache_clear()  # as after a start of the app
    h.look()
    assert [c["pr"] for c in h.chats.list() if c["id"] == chat_id] == [0]
    assert [c["pr"] for c in h.working_chats()] == [0]
    assert h.agent("state", [])


@needs_node
def test_a_pr_of_another_branch_is_under_working_from_the_start_of_the_build(h, w, chat):  # noqa: F811
    x = chat(gate=True)
    h.repos["Skills"].github = "me/Skills"
    pr = other_pr(20, "another-branch")
    show(h, w, {**pr, "url": pr["url"].replace("/app/", "/Skills/")}, repo="Skills")
    assert "Skills:pr-20" in lists(h)["PRs"]
    h.builds.start(x, TASK.replace("\n", "\npr: 20\n", 1))
    assert not (chat.folder / "state.json").exists()
    found = lists(h, with_working=True)
    assert "Skills:pr-20" in found["Working"] and x not in found["Working"] and "Skills:pr-20" not in found["PRs"]
    assert f"the chat {x} works on it" in h.agent("state", [])
    (chat.folder / "release").touch()
    ended(h, x)
    until(lambda: not h.chats.about(x)["busy"])
    assert "Skills:pr-20" in lists(h)["PRs"]
