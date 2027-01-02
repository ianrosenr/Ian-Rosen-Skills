"""The app of shipit home with made-up data, for the test container. Only try_home.py starts it, in a sandbox.

The repo, the PR and the false programs come from home_world.py. A change needs another state on the screen -> add it here or there, in the same branch.
"""

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import home_world

# A false build of a work chat. It writes its step, and the rows of its test lock for the false ps.
WORK = r'''
import os, pathlib, sys, time
parent, me = os.getppid(), os.getpid()
chat = pathlib.Path.cwd().name
run = pathlib.Path(os.popen("git rev-parse --git-common-dir").read().strip()).resolve() / "shipit" / "work" / chat
with (run / "steps.log").open("a") as f:
    lines = ["impl-1: done", "review-1: first the checks of the repo run", "review-1: the checks of the repo pass", "review-1: started"]
    f.write("".join(f"{x}\n" for x in (lines if "login" in chat else ["impl-1: started"])))
lock = f"{me * 100} {me} lockf -k /tmp/tests.lock pytest\n"
with (pathlib.Path.home() / "ps").open("a") as f:
    f.write(lock + (f"{me * 100 + 1} {me * 100} python3 -m pytest\n" if "login" in chat else ""))
end = time.time() + 3600
while time.time() < end and os.getppid() == parent:
    time.sleep(1)
'''
TASK = "# A change\n\n## Goal\nThe change.\n\n## Why\nThe owner asked.\n\n## Done when\n- It works.\n\n## Decisions that apply\n- None.\n\n## Out of scope\n- All else.\n\n## Files\n- read: `plan.md`\n"

# A false shipit. T-4 works for some minutes, and then nothing changed.
SHIPIT = r'''
import json, os, pathlib, sys, time
parent = os.getppid()
lock = pathlib.Path.home() / ".claude/shipit/waves/me--app.lock"
if not sys.argv[2:]:  # with a number: it corrects a PR
    pathlib.Path(".git/shipit/wave-stop").unlink(missing_ok=True)  # an old stop, as wave.py does
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"pid": os.getpid(), "started": time.strftime("%Y-%m-%d %H:%M %z"), "stop": os.path.abspath(".git/shipit/wave-stop")}))
    pathlib.Path(".git/shipit/wave.log").write_text(time.strftime("%Y-%m-%d %H:%M:%S %z") + " T-4: runs: impl-1\n")
    run = pathlib.Path(".git/shipit/T-4")  # a Codex session builds T-4: what skills/shipit/sessions.py and provider_codex.py write while it runs
    run.mkdir(parents=True, exist_ok=True)
    (run / "session-impl-1-start.json").write_text(json.dumps({"provider": "codex", "model": "gpt-b"}))
    events = [{"type": "item.started", "item": {"id": "i1", "type": "command_execution", "command": "/bin/zsh -lc 'git status && ls'"}}, {"type": "item.completed", "item": {"id": "i2", "type": "agent_message", "text": "I read the spec. The search needs an index."}},
              {"type": "item.started", "item": {"id": "i3", "type": "file_change", "changes": [{"path": os.path.abspath("src/search.py")}]}}, {"type": "item.started", "item": {"id": "i4", "type": "command_execution", "command": "/bin/zsh -lc 'uv run pytest -q'"}}]
    (run / "session-impl-1-events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
end = time.time() + 180
while time.time() < end and os.getppid() == parent and not pathlib.Path(".git/shipit/wave-stop").exists():
    time.sleep(1)
if not sys.argv[2:]:
    lock.unlink(missing_ok=True)
'''


def corrections(w):
    """One PR for each state of the correction of a failed check, and its state file. No script of a correction starts: each state says that one ran."""
    mine = {**home_world.PR, "baseRefName": "main", "author": {"login": "me"}, "statusCheckRollup": [{"status": "COMPLETED", "conclusion": "FAILURE", "name": "test"}]}
    states = {11: ("Keep the list sorted", "keep-sorted", {"state": "works", "pid": os.getpid()}),  # the false ps says that this process is the script
              12: ("Set the upload limit", "upload-limit", {"state": "failed", "head": "abc123", "text": "The test needs a key that only you can add in the settings of the repo."}),
              13: ("Correct the date format", "date-format", {"state": "corrected", "files": ["src/dates.py"], "code": ["src/dates.py"]})}
    (Path(os.environ["HOME"]) / "fix").write_text(str(os.getpid()))  # this process is its script, for the false ps
    folder = w.app / ".git" / "shipit" / "checks"
    folder.mkdir(parents=True, exist_ok=True)
    prs = []
    for number, (title, branch, state) in states.items():
        (folder / f"{number}.json").write_text(json.dumps(state))
        passed = {"statusCheckRollup": home_world.PR["statusCheckRollup"]} if state["state"] == "corrected" else {}
        prs.append({**mine, "number": number, "title": title, "url": f"https://github.com/me/app/pull/{number}", "headRefName": branch, "body": f"## Summary\n{title}.", **passed})
    return prs


# A draft chunk after the plan of home_world: its grill session waits for the check mark.
DRAFT = """### Chunk 2: Search | status: draft
- [ ] Grill session
- [ ] Architecture session
"""


def planning(w, name, chunk):
    """One more repo. It waits for its architecture session, or for its ready check."""
    folder = w.root / name
    folder.mkdir()
    (folder / "plan.md").write_text(chunk)
    for args in (["init", "-qb", "main"], ["add", "plan.md"], ["commit", "-qm", "plan"], ["update-ref", "refs/remotes/origin/main", "HEAD"]):
        subprocess.run(["git", *args], cwd=folder, check=True)


def world(folder):
    """The made-up repo with a main, and the false programs."""
    folder.mkdir()
    w = home_world.World(folder)
    (w.app / "plan.md").write_text(home_world.PLAN + DRAFT)
    os.environ.update(w.env)
    for name, text in (("ship.py", SHIPIT), ("open", "#!/bin/sh\n"), ("osascript", "#!/bin/sh\necho 'button returned:Allow'\n"),  # no window and no dialog on the Mac
                       ("ps", "#!/bin/sh\n[ \"$1\" = -axo ] && exec cat \"$HOME/ps\"\n"
                       "[ \"$4\" = \"$(cat \"$HOME/fix\" 2>/dev/null)\" ] && exec echo 'python3 checks_pr.py'\n"  # the correction of PR 11
                       "kill -0 \"$4\" 2>/dev/null && echo 'python3 ship.py'\n"), ("work.py", WORK)):  # the app asks ps. The sandbox stops the real one
        (folder / "bin" / name).write_text(text)
        (folder / "bin" / name).chmod(0o755)
    (folder / "bin" / "python3").symlink_to(sys.executable)
    later = {**home_world.PR, "number": 8, "title": "Show the login errors", "url": "https://github.com/me/app/pull/8", "headRefName": "login-errors", "baseRefName": "main", "body": "## Summary\nThe form says why a login fails.\nMerge after: #7"}
    w.later = later
    draft = {**later, "number": 9, "title": "Add a dark theme", "url": "https://github.com/me/app/pull/9", "headRefName": "dark-theme", "body": "## Summary\nA dark theme.", "isDraft": True,
             "statusCheckRollup": [{"status": "IN_PROGRESS"}]}
    w.draft = draft
    stuck = {**draft, "number": 15, "title": "Add a print view", "url": "https://github.com/me/app/pull/15", "headRefName": "print-view", "headRefOid": "57uck15", "body": "## Summary\nA page to print.",
             "statusCheckRollup": []}  # a draft of shipit with no check for 10 minutes: its record is below
    w.stuck = stuck
    w.set_prs([later, {**home_world.PR, "baseRefName": "main"}, draft, stuck])  # #8 needs #7, so the list shows the order words. #9 is a draft, #15 is a stuck draft
    (folder / "me").mkdir()
    (folder / "me" / ".zshrc").write_text("PROMPT='me@mac %1~ %% '\nHISTFILE=\n")  # a terminal of the window: no real user or host name on a picture
    (folder / "me" / ".gitconfig").write_text("[user]\nname = test\nemail = test@example.com\n")
    for args in (["add", "plan.md"], ["commit", "-qm", "plan"], ["update-ref", "refs/remotes/origin/main", "HEAD"]):
        subprocess.run(["git", *args], cwd=w.app, check=True)
    planning(w, "notes", "### Chunk 3: Sync | status: draft\n- [x] Grill session\n- [ ] Architecture session\n")
    planning(w, "shop", "### Chunk 4: Checkout page | status: draft\n- [x] Grill session\n- [x] Architecture session\n")
    # The item with open questions gets a real folder, so its check mark starts a session.
    item = w.root / "app-worktrees" / "T-2"
    subprocess.run(["git", "worktree", "add", "-q", "-b", "t-2-delete", str(item)], cwd=w.app, check=True)
    (item / "IMPLEMENTME.md").write_text("# T-2: Delete old files\n> - [ ] T-2: Delete old files | done: gone\n\n## Questions\n- Which files? All, or only old ones?\n- When? At night, or by hand?\n")
    w.set_result(json.loads(json.dumps(home_world.RESULT).replace("/w/app-worktrees/T-2", str(item)).replace("in /w/app.", f"in {w.app}.")))
    return w


def main(folder):
    parent = os.getppid()
    w = world(folder / "world")
    import actions
    import builds
    import drafts
    drafts.register(w.app / ".git", w.stuck["number"], w.stuck["headRefName"], w.stuck["headRefOid"])
    drafts.save(w.app / ".git", w.stuck["number"], seen=[w.stuck["headRefOid"], 0])
    import home as app
    import work_pr
    actions.ROLES = folder / "world" / "bin" / "ship.py"
    builds.SCRIPT = folder / "world" / "bin" / "work.py"
    (folder / "home").mkdir()
    reading = w.root / "reading"  # a repo with no plan.md: the app only looks at it
    for args in (["init", "-q", "-b", "main", str(reading)], ["-C", str(reading), "remote", "add", "origin", "https://github.com/me/reading.git"]):
        subprocess.run(["git", *args], check=True)
    pr = {**home_world.PR, "number": 3, "title": "Add the list of books", "url": "https://github.com/me/reading/pull/3", "headRefName": "books", "mergeable": "CONFLICTING"}
    app.repos.open_prs = lambda name, real=app.repos.open_prs: [pr] if name == "me/reading" else real(name)  # the false gh has one list for each repo
    item = w.app / ".git" / "shipit" / "T-4"  # the major steps on the page of an item
    item.mkdir(parents=True, exist_ok=True)
    now = time.time()
    began = {"impl-1": 800, "review-1": 500, "impl-2": 300, "review-2": 60}  # seconds ago
    agents = {label: {"done": label != "review-2", "at": now - ago} for label, ago in began.items()}
    (item / "state.json").write_text(json.dumps({"plan": "made up", "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 900)), "agents": agents,
                                                "repo_checks": {"1": {"passed": True, "at": now - 510}}}))
    (item / "impl-1.json").write_text('{"status": "done"}')
    (item / "review-1.json").write_text('{"verdict": "findings"}')
    for name, ago in (("impl-1.json", 520), ("review-1.json", 320)):
        os.utime(item / name, (now - ago,) * 2)
    home = app.Home(folder / "home", w.root, app.page.PORT, folder / "home" / "repos.txt")
    home.page = app.page.URL
    for r in home.repos.values():
        r.refresh()
    home.look()
    for job in (home.server.serve_forever, home.check_accounts, home.watch):
        threading.Thread(target=job, daemon=True).start()
    home.do_send({"chat": app.LEAD, "text": "What waits for me, and what do I do first?"})
    home.work("app", "Correct the text of the login page", "ASK the owner for the color of the button.")
    home.work("app", "Make the search faster", "WAIT until the tests end.")
    login = home.work("app", "Show the login errors", "Start the build.")
    export = home.work("app", "Export the list", "Start the build.")
    for chat in (login, export):
        home.builds.start(chat, TASK)
    # The key of one made-up chat, to send its message with `act.py tell-lead` from outside the sandbox: the sandbox stops that call here.
    (folder / "chat-key").write_text(home.doors.key(login))
    mapped = home.work("app", "Add a map to the contact page", "WAIT until the tests end.")  # it works on PR 16, which has another branch
    run = work_pr.run_dir(Path(home.chats.all[mapped]["cwd"]))
    run.mkdir(parents=True, exist_ok=True)
    (run / "instructions.md").write_text("# Add a map\npr: 16\n")
    contact = {**w.later, "number": 16, "title": "Add a contact page", "url": "https://github.com/me/app/pull/16", "headRefName": "contact-page", "headRefOid": "c0n7ac7", "body": "## Summary\nA contact page."}
    branch = login.split(":")[1]  # the open PR of this chat: its row shows the line too
    held = {**home_world.PR, "baseRefName": "main", "number": 10, "url": "https://github.com/me/app/pull/10", "title": "T-4: Search", "headRefName": "t-4-search", "headRefOid": "def456"}
    fix = {**w.later, "number": 14, "url": "https://github.com/me/app/pull/14", "title": "Fix the signup form", "headRefName": "signup-form", "author": {"login": "me"}, "headRefOid": "f1x123", "body": "## Summary\nThe form takes long names.", "mergeable": "CONFLICTING"}
    w.set_prs([{**w.later, "headRefName": branch}, {**home_world.PR, "baseRefName": "main"}, w.draft, held, *corrections(w), fix, w.stuck, contact])  # the fix waits: a correction of a check runs in the repo
    for r in home.repos.values():
        r.refresh()
    home.conflicts.refresh()  # the name of the owner: the app corrects only their PRs
    home.look()
    home.agent("hold", [held["url"], "It still has the video length that you no longer pick"], app.LEAD)
    import restart
    restart.decide = lambda home: False  # no restart in the test: the window shows a new version that waits, and a queue when no question is open
    home.versions.running, home.versions.pending = "1a2b3c4d5e6f", "6f5e4d3c2b1a"
    part = folder / "link.part"
    part.write_text(home.enter())
    part.rename(folder / "link")
    while os.getppid() == parent:  # try_home.py ended by a crash -> this ends too
        time.sleep(1)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
