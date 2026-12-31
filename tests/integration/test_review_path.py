"""A safe change of a work chat opens its PR with no review agent. A script decides it: skills/shipit/review_path.py."""
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_world import CLEAN, CODE, SHIPIT  # noqa: E402
from test_work import TASK, Chat  # noqa: E402

sys.path.insert(0, str(SHIPIT))
import automerge  # noqa: E402
import pr_proof  # noqa: E402
import review_path  # noqa: E402
import work  # noqa: E402
import work_body  # noqa: E402
from shell import Stop  # noqa: E402

CHECKS = "## Checks\n- `true`\n- Test command: `true`\n"
LIST = "app/pay/  it takes money\n"
BASE = {"README.md": "read\n", "AGENTS.md": CHECKS, ".github/shipit-critical.txt": LIST, "src/a.py": "a\n", "web/xterm.js": "a\n", "web/xterm-LICENSE.txt": "MIT\n"}
TEST = {"tests/test_a.py": "def test_a():\n    pass\n"}
PROOF = {"real_run": {"did": "I used the change.", "command": "python3 src/a.py", "output": "x"}, "before_you_merge": ["Nothing is deleted."],
         "proof": [{"item": "Done when 1: x", "kind": "run", "did": "I ran a.", "command": "python3 src/a.py", "output": "x", "fails_without": "pytest -> 1 failed"}]}


def write(folder, files):
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(text if isinstance(text, bytes) else text.encode())


def git(folder, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()


# ------------------------------------------------------------ the decision, on a real repo

def lines(n):
    return "".join(f"x{k} = {k}\n" for k in range(n))


WEB = {"web/a.js": lines(200), **TEST}
CASES = [  # id, the files of the change, the path, a word of the reason, changes of main
    ("documents of any size", {"README.md": lines(500), "docs/x.md": "a\n"}, "documentation", "only documentation", {}),
    ("documents with no list and no checks", {"README.md": "new\n"}, "documentation", "", {"AGENTS.md": None, ".github/shipit-critical.txt": None}),
    ("a document that the list names", {"docs/x.md": "a\n"}, "full", "critical", {".github/shipit-critical.txt": "docs/  law\n"}),
    ("a text for agents", {"AGENTS.md": CHECKS + "more\n"}, "full", "critical", {}),
    ("documents and a check that fails", {"README.md": "new\n"}, "full", "check", {"AGENTS.md": "## Checks\n- `false`\n"}),
    ("frontend of any size", WEB, "frontend", "frontend", {}),
    ("frontend with no list", WEB, "frontend", "", {".github/shipit-critical.txt": None}),
    ("frontend below src with index.html", {"src/a.tsx": lines(80), "index.html": "<p></p>\n", **TEST}, "frontend", "", {"index.html": "<p>\n"}),
    ("src with no index.html", {"src/a.tsx": lines(80), **TEST}, "full", "changed lines", {}),
    ("49 lines, tests do not count", {"src/a.py": lines(48), "tests/test_a.py": lines(200)}, "small", "49 changed lines without documentation and tests", {}),  # 48 added and 1 removed
    ("50 lines, tests do not count", {"src/a.py": lines(49), "tests/test_a.py": lines(200)}, "full", "50 changed lines without documentation and tests", {}),
    ("documentation lines do not count", {"src/a.py": "b\n", "docs/x.md": lines(500), **TEST}, "small", "small", {}),
    ("small with no list", {"src/a.py": "b\n", **TEST}, "full", "no .github/shipit-critical.txt", {".github/shipit-critical.txt": None}),
    ("a critical file", {"app/pay/a.py": "b\n", **TEST}, "full", "critical", {}),
    ("a server file below web", {"web/server.js": lines(80), **TEST}, "full", "changed lines", {}),
    ("a build setting", {"web/vite.config.ts": lines(80), **TEST}, "full", "changed lines", {}),
    ("a copied library", {"web/xterm.js": lines(80), **TEST}, "full", "lines", {}),
    ("another file type", {"web/data.json": lines(80), **TEST}, "full", "changed lines", {}),
    ("node code below web", {"web/x.js": "import fs from 'node:fs'\n" + lines(80), **TEST}, "full", "changed lines", {}),
    ("a login in frontend code", {"web/a.js": "showLogin()\n", **TEST}, "full", "secret", {}),
    ("a token in a small change", {"src/a.py": "t = read_token()\n", **TEST}, "full", "secret", {}),
    ("a secret path", {"web/session_token.css": "a {}\n", **TEST}, "full", "secret", {}),
    ("localStorage alone is no secret", {"web/a.js": "localStorage.setItem('theme', key)\nconst author = 1\n", **TEST}, "frontend", "", {}),
    ("a binary file", {"web/a.png": b"\x00\x01", **WEB}, "full", "binary", {}),
    ("code with no changed test", {"web/a.js": "b\n"}, "full", "no test changed", {}),
    ("only text on the small path needs no test", {"skills_note/a.md": "b\n"}, "small", "", {}),
    ("a server action below web", {"web/actions.ts": "'use server'\n" + lines(80), **TEST}, "full", "changed lines", {}),
    ("a node module by import()", {"web/a.js": "await import('node:fs')\n" + lines(80), **TEST}, "full", "changed lines", {}),
    ("a database driver below web", {"web/db.ts": "import pg from 'pg'\n" + lines(80), **TEST}, "full", "changed lines", {}),
    ("a route of a server", {"web/app/route.ts": lines(80), **TEST}, "full", "changed lines", {}),
    ("a server file by its name", {"web/server-main.js": lines(80), **TEST}, "full", "changed lines", {}),
    ("a setting of a build tool", {"web/webpack.prod.js": lines(80), **TEST}, "full", "changed lines", {}),
    ("script injection", {"web/a.js": "el.innerHTML = name\n", **TEST}, "full", "reviewer must read", {}),
    ("data to another host", {"web/a.js": "fetch(target, {body})\n", **TEST}, "full", "reviewer must read", {}),
    ("a request to the own server", {"web/a.js": "fetch('/items')\n", **TEST}, "frontend", "", {}),
    ("a query in a small change", {"src/a.py": "db.execute(f'select {x}')\n", **TEST}, "full", "reviewer must read", {}),
    ("a removed owner check", {"src/a.py": "b\n", **TEST}, "full", "reviewer must read", {"src/a.py": "if item.owner != user: stop()\n"}),
    ("a process in a test", {**WEB, "tests/test_b.py": "subprocess.run(x)\n"}, "full", "reviewer must read", {}),
    ("a token in a document", {"README.md": "ghp_" + "a1B2" * 9 + "\n"}, "full", "secret", {}),
    ("a document with a script", {"docs/a.html": "<script>x()</script>\n"}, "full", "script", {}),
    ("an event handler after a slash", {"docs/a.svg": "<svg/onload=x()></svg>\n"}, "full", "script", {}),
    ("an event handler after a quote", {"docs/a.html": '<img alt="a"onerror=x()>\n'}, "full", "script", {}),
    ("a script with a namespace", {"docs/a.svg": "<s:script>x()</s:script>\n"}, "full", "script", {}),
    ("an event handler in a page", {"web/a.html": "<svg/onload=x()></svg>\n", **TEST}, "full", "reviewer must read", {}),
    ("a React handler on the line of its tag", {"web/a.jsx": "<button onClick={save}>\n", **TEST}, "frontend", "", {}),
    ("a React handler on its own line", {"web/a.tsx": "<button\n  onClick={save}\n  onChange = {(e) => set(e)}\n>\n", **TEST}, "frontend", "", {}),
    ("a React handler in a .js and a .ts file", {"web/a.js": "<input onChange = {set} />\n", "web/b.ts": "<input onBlur={set} />\n", **TEST}, "frontend", "", {}),
    ("an event handler as text in a script", {"web/a.jsx": "const s = '<svg/onload=x()>'\n", **TEST}, "full", "reviewer must read", {}),
    ("a text handler after a React handler", {"web/a.js": "const s = '<a onClick={a} onload=x()>'\n", **TEST}, "full", "reviewer must read", {}),
    ("a brace value in a page is a script", {"web/a.html": "<body onload={x()}>\n", **TEST}, "full", "reviewer must read", {}),
    ("a text handler on its own line with no quote", {"web/a.html": "<img src=x\n  onerror=x()>\n", **TEST}, "full", "reviewer must read", {}),
    ("a text handler with spaces at the sign", {"web/a.svg": '<svg\n  onload = "x()"\n></svg>\n', **TEST}, "full", "reviewer must read", {}),
    ("a text handler in a template string", {"web/a.js": "const s = `<img src=x\n  onerror=x()>`\n", **TEST}, "full", "reviewer must read", {}),
    ("a default of a handler property", {"web/a.jsx": "function A({\n  onClose = () => {},\n}) {}\n", **TEST}, "frontend", "", {}),
    *((f"raw data in a template: {name}", {name: line + "\n", **TEST}, "full", "reviewer must read", {}) for name, line in (
        ("views/a.ejs", "<p><%- name %></p>"), ("views/a.hbs", "<p>{{{ name }}}</p>"), ("src/a.vue", '<p v-html="name"></p>'), ("src/a.svelte", "<p>{@html name}</p>"),
        ("views/a.blade.php", "<p>{!! $name !!}</p>"), ("views/a.erb", "<p><%== name %></p>"), ("views/a.ejs", "<svg/onload=x()></svg>"))),
    ("a plain line in a template", {"views/a.ejs": "<p><%= name %></p>\n", **TEST}, "small", "", {}),
    *((f"a text handler in a .{kind} file", {f"web/a.{kind}": "const s = `<img src=x\n  onerror=x()>`\n", **TEST}, "full", "reviewer must read", {}) for kind in ("mjs", "cjs", "mts", "cts")),
    ("a brace value in a .mjs file", {"web/a.mjs": "const s = `<img src=x\n  onerror={x()}>`\n", **TEST}, "full", "reviewer must read", {}),
    ("a quoted handler after spaces in a script", {"web/a.js": 'const s = `<img src=x\n  onerror = "x()">`\n', **TEST}, "full", "reviewer must read", {}),
    *((f"a script link split in a page: {name}", {f"web/a.html": text, **TEST}, "full", "reviewer must read", {}) for name, text in (
        ("a tab", '<a href="java&#9;script:x()">a</a>\n'), ("a line end", '<a href="java\nscript:x()">a</a>\n'))),
    ("a change completes a split script link", {"web/a.html": '<a href="java\nscript:x()">a</a>\n', **TEST}, "full", "reviewer must read", {"web/a.html": '<a href="java\n">a</a>\n'}),
    ("a redirect in a small server script", {"src/a.ts": "res.redirect(to)\n", **TEST}, "full", "reviewer must read", {}),
    ("a removed role check in a server script", {"src/a.js": "b\n", **TEST}, "full", "reviewer must read", {"src/a.js": "if (user.role !== 'a') stop()\n"}),
    *((f"a script sink: {line}", {"web/a.js": line + "\n", **TEST}, "full", "reviewer must read", {}) for line in (
        "a.href = item.url", "location.assign(url)", "location.replace(url)", "$(el).html(name)", "r.createContextualFragment(name)", "el.setHTMLUnsafe(name)")),
    ("a filter with no escape in a page", {"web/a.html": "<p>{{ name|safe }}</p>\n", **TEST}, "full", "reviewer must read", {}),
    ("an encoded script link in a page", {"web/a.html": '<a href="java&#115;cript:x()">a</a>\n', **TEST}, "full", "reviewer must read", {}),
    *((f"a risk on a server: {line}", {"src/a.py": line + "\n", **TEST}, "full", "reviewer must read", {}) for line in (
        "yaml.load(body)", "archive.extractall(dest)", "render_template_string(text)", "Markup(name)", "exec.Command(name)")),
    *((f"a sink by name or by value: {line}", {"web/a.jsx": line + "\n", **TEST}, "full", "reviewer must read", {}) for line in (
        'el.setAttribute("href", item.url)', "el.setAttribute('onclick', text)", "el.setAttribute(name, value)", "<a href={item.url}>a</a>", "<form action = {to}>", "Function(text)()")),
    ("a plain attribute and a function", {"web/a.js": 'el.setAttribute("aria-label", name)\nel.setAttribute("data-id", id)\nconst f = function () {}\nisFunction(f)\n', **TEST}, "frontend", "", {}),
    *((f"a security control: {line}", {"src/a.py": line + "\n", **TEST}, "full", "reviewer must read", {}) for line in (
        "@csrf_exempt", 'allow_origins=["*"]', "ctx.check_hostname = False", "ctx = ssl._create_unverified_context()", "tls.Config{InsecureSkipVerify: true}", "ctx.verify_mode = ssl.CERT_NONE")),
    *((f"a removed security control: {line}", {"src/a.py": "b\n", **TEST}, "full", "reviewer must read", {"src/a.py": line + "\n"}) for line in (
        "if not hmac.compare_digest(a, b): stop()", "name = html.escape(name)", "name = sanitize(name)")),
    *((f"a component of a server framework: {name}", {"web/app/page.tsx": 'import { db } from "@/lib/db"\n' + lines(80), **TEST}, "full", "changed lines", {name: text}) for name, text in (
        ("web/package.json", '{"dependencies": {"next": "15.0.0"}}\n'), ("package.json", '{"devDependencies": {"@sveltejs/kit": "2"}}\n'))),
    ("a client package below web", {"web/a.tsx": lines(80), **TEST}, "frontend", "", {"web/package.json": '{"dependencies": {"react": "19"}}\n'}),
    ("an async default component", {"web/a.tsx": "export default async function Page() {}\n" + lines(80), **TEST}, "full", "changed lines", {}),
    ("an encoded script link in a document", {"docs/a.html": '<a href="java&#115;cript:x()">a</a>\n'}, "full", "script", {}),
    ("a script link over two lines", {"docs/a.html": '<a href="java&#9;scr\nipt:x()">a</a>\n'}, "full", "script", {}),
    ("a name that git quotes", {"web/caf\u00e9.js": "el.innerHTML = name\n", **TEST}, "full", "file name", {}),
    ("a name that git quotes, in a test", {"web/a.js": "b\n", "tests/test_\u00e9.py": "urlopen(x)\n"}, "full", "file name", {}),
    ("a name with the text of a diff line", {"web/x b/y.js": "el.innerHTML = name\n", **TEST}, "full", "reviewer must read", {}),
    ("a plain picture in docs", {"docs/a.svg": '<svg xmlns="http://www.w3.org/2000/svg"></svg>\n'}, "documentation", "", {}),
    ("a check that commits", WEB, "full", "during the checks", {"AGENTS.md": "## Checks\n- `git -c user.name=t -c user.email=t@t commit -q --allow-empty -m x`\n- Test command: `true`\n"}),
    ("no test command", WEB, "full", "test command", {"AGENTS.md": "## Checks\n- `true`\n"}),
    ("a check fails", WEB, "full", "check", {"AGENTS.md": "## Checks\n- `false`\n- Test command: `true`\n"}),
    ("a check does not run", WEB, "full", "check", {"AGENTS.md": "## Checks\n- `no-such-program-x`\n- Test command: `true`\n"}),
    ("the tests fail", WEB, "full", "check", {"AGENTS.md": "## Checks\n- `true`\n- Test command: `false`\n"}),
]


def repo(tmp, main_changes=None, files=None):
    """A clone with a GitHub in a folder, on a branch with one commit after main. Return (the clone, the commit of main)."""
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(tmp / "origin.git")], check=True)
    subprocess.run(["git", "clone", "-q", str(tmp / "origin.git"), str(tmp / "app")], check=True, capture_output=True)
    app = tmp / "app"
    write(app, {k: v for k, v in {**BASE, **(main_changes or {})}.items() if v is not None})
    git(app, "checkout", "-q", "-B", "main")
    git(app, "add", "-A")
    git(app, "commit", "-q", "-m", "start")
    git(app, "push", "-q", "origin", "main")
    base = git(app, "rev-parse", "HEAD")
    git(app, "checkout", "-q", "-b", "work-x-1")
    write(app, files or {"README.md": "new\n"})
    git(app, "add", "-A")
    git(app, "commit", "-q", "-m", "change")
    return app, base


def decide(app, base, place, spec=TASK, repo="me/app", found=None):
    return review_path.decide(app, place, spec, base, "main", "work-x-1", repo, lambda push: found)


@pytest.mark.parametrize("files, path, why, main_changes", [c[1:] for c in CASES], ids=[c[0] for c in CASES])
def test_the_path_of_a_change(tmp_path, files, path, why, main_changes):
    app, base = repo(tmp_path, main_changes, files)
    got = decide(app, base, tmp_path / "place")
    assert got[0] == path and why in got[1], got


def pushed(app, place):
    git(app, "push", "-q", "origin", "work-x-1")


def earlier_build(app, place):
    write(place, {"run-1/state.json": json.dumps({"agents": {"impl-1": {}}})})


def moved_base(app, place):
    git(app, "reset", "-q", "--soft", "HEAD~1")
    git(app, "commit", "-q", "-m", "again")
    git(app, "commit", "-q", "--allow-empty", "-m", "more")
    git(app, "push", "-q", "origin", "HEAD~1:main")


DOUBTS = [  # id, what happens before the decision, the arguments, a word of the reason
    ("an earlier build", earlier_build, {}, "earlier build"),
    ("a chat that had a PR", lambda app, place: write(place, {"work.json": "{}"}), {}, "earlier build"),
    ("an unreadable state", lambda app, place: write(place, {"run-1/state.json": "{"}), {}, "earlier build"),
    ("no GitHub", None, {"repo": ""}, "no GitHub"),
    ("a PR line", None, {"spec": "# x\npr: #3\n\n## Goal\nx\n"}, "PR"),
    ("a merge of main", None, {"spec": "# x\nmerge main: yes\n\n## Goal\nx\n"}, "merge"),
    ("an open PR", None, {"found": {"number": 3}}, "PR"),
    ("a branch on GitHub", pushed, {}, "on GitHub"),
    ("another base than main", moved_base, {}, "main"),
    ("GitHub does not answer", lambda app, place: git(app, "remote", "set-url", "origin", str(app / "none")), {}, "could not decide"),
    ("an unknown base", None, {"base": "0" * 40}, "main"),
]


@pytest.mark.parametrize("before, more, why", [c[1:] for c in DOUBTS], ids=[c[0] for c in DOUBTS])
def test_each_doubt_gives_the_full_review(tmp_path, before, more, why):
    app, base = repo(tmp_path)
    place = tmp_path / "place"
    place.mkdir()
    if before:
        before(app, place)
    more = dict(more)
    path, reason = decide(app, more.pop("base", base), place, **more)
    assert path == "full" and why in reason, reason


@pytest.mark.parametrize("name, found", [
    *((n, True) for n in ("loginForm(user)", "LoginPage", "loginUser", "logins", "log_out()", "logOut", "signInWithEmail", "signInButton", "signupForm", "signInGoogle", "masterKey", "privKey", "pwd", "private_key")),
    *((n, False) for n in ("logInfo(x)", "logInput", "log output", "design input", "signing", "author", "localStorage", "keydown")),
])
def test_the_names_of_logins_and_secrets(name, found):
    assert bool(review_path.SECRETS.search(name)) is found


@pytest.mark.parametrize("answer", [{"status": "done", "proof": True}, {"status": "done", "notes": 7}, {"status": "done", **PROOF, "real_run": {"did": "x", "steps": 5}}], ids=["proof", "notes", "steps"])
def test_an_answer_of_the_builder_with_a_wrong_form_gets_the_full_review(tmp_path, answer):
    c = chat_of(tmp_path, {"impl-1": {**SMALL, "resumed": {"summary": "s", **answer}}, "review-1": CLEAN})
    assert c.work()["state"] == "pr", c.out
    assert c.labels() == ["impl-1", "impl-1+", "review-1"]
    assert json.loads((c.place / "path.json").read_text())["path"] == "full"


@pytest.mark.parametrize("then, why", [("echo z >> src/a.py", "folder changed"), ("git commit -q --allow-empty -m more", "folder changed")], ids=["a changed folder", "a changed commit"])
def test_a_change_after_the_question_gets_the_full_review(tmp_path, then, why):
    script = f"if test -f ../asked; then {then}; else touch ../asked; fi"
    c = chat_of(tmp_path, {"impl-1": {**SMALL, "script": script}, "review-1": CLEAN})
    assert c.work()["state"] == "pr", c.out
    assert c.labels() == ["impl-1", "impl-1+", "review-1"] and why in json.loads((c.place / "path.json").read_text())["reason"]
    assert not c.git("status", "--porcelain", "--untracked-files=no") and c.pushed() == c.git("rev-parse", "HEAD")


def test_a_command_that_fails_at_the_question_gives_a_reason(tmp_path):
    repo(tmp_path)

    def ask(label, prompt):
        raise Stop("git failed")

    build = SimpleNamespace(run_dir=tmp_path, wt=tmp_path / "app", agents=SimpleNamespace(ask=ask))
    assert "a command failed" in work.WorkBuild.ask_proof(build, "impl-1", TASK, "small", "why")


def test_a_commit_after_the_decision_gets_the_full_review(tmp_path):
    app, base = repo(tmp_path, files={"src/a.py": "b\n", **TEST})
    saved = {}

    class State(dict):
        def save(self, **more):
            saved.update(more)

    def ask_proof(*args):  # a process that the builder left, between the decision and the question
        git(app, "commit", "-q", "--allow-empty", "-m", "late")
        return ""

    build = SimpleNamespace(state=State(agents={}, base=base, main="main", push="work-x-1"), wt=app, place=tmp_path / "place", repo="me/app", find_pr=lambda push: None,
                            implementations=lambda: [], ask_proof=ask_proof, head=lambda: git(app, "rev-parse", "HEAD"), git=lambda *a, **k: git(app, *a),
                            record=lambda commit: None, log=lambda line: None, agents=SimpleNamespace(stopping=lambda: False))
    chosen = work.WorkBuild.choose(build, SimpleNamespace(implement=lambda label: (label, None)), TASK)
    assert chosen["path"] == "full" and "after the script checked it" in chosen["reason"] and saved["path"] == chosen


def test_a_security_note_on_a_document_change_gets_the_full_review(tmp_path):
    noted = {**BUILT, "answer": {**BUILT["answer"], "notes": [{"text": "src/a.py:1: open", "security": True}]}}
    c = chat_of(tmp_path, {"impl-1": noted, "review-1": CLEAN})
    assert c.work()["state"] == "pr", c.out
    assert "security note" in json.loads((c.place / "path.json").read_text())["reason"]


@pytest.mark.parametrize("new_chat", [False, True], ids=["the same chat", "another chat"])
def test_a_change_of_an_unread_pr_reviews_from_main(tmp_path, new_chat):
    c = chat_of(tmp_path, {"impl-1": BUILT})
    assert c.work()["state"] == "pr", c.out
    if new_chat:
        (c.place / "work.json").unlink()
    c.cfg({"impl-1": CODE, "review-1": CLEAN})
    assert c.work(TASK.replace("# The app says x", "# The app says y\npr: #20"))["state"] == "pr", c.out
    review = [x for x in c.calls() if x["label"] == "review-1"][-1]["prompt"]
    assert c.git("rev-parse", "origin/main") in review and "## Earlier changes with no review" in review and "impl-1" in review
    body = c.pr()["body"]
    assert "This review read all changes of the PR" in body and not work_body.unread_left(body)


# ------------------------------------------------------------ the critical list of this repo

def test_the_critical_list_of_this_repo_hits_each_named_file():
    root = Path(__file__).resolve().parents[2]
    listed = (root / automerge.LIST).read_text()
    assert all(len(line.split(None, 1)) == 2 for line in listed.splitlines() if line and not line.startswith("#"))
    named = ["home/server.py", "home/actions.py", *(f"home/{p.name}" for p in (root / "home").glob("pty_*")), "home/plan_merge.py", "rules/contracts.json", "home/web/pty.js",
             "home/web/app.js", "home/web/markdown.js", "home/accounts.py", "home/terminals.py", "skills/shipit/automerge.py",
             "home/chats.py", "home/repos.py", "home/question_sessions.py"]
    for path in named:
        assert set(automerge.critical({path: 1}, "", listed)) - {"agent instructions, a workflow or a script"}, path
    keyed = [f"home/web/{p.name}" for p in (root / "home" / "web").glob("*.js") if "Terminal-Key" in p.read_text() or "terminals-key" in p.read_text()]
    assert keyed and set(keyed) <= set(named)


# ------------------------------------------------------------ the whole build


@pytest.mark.parametrize("text", ["## Reviews", "```", "x\n\n## Reviews\n- clean", "a\n```\nb"], ids=["a heading", "a fence", "a heading below", "a fence below"])
def test_the_text_of_an_agent_cannot_hide_that_no_reviewer_read_the_pr(text):
    spec = f"# T\n\n## Why\n{text}\n"
    proof = "## Proof: no real run\nOnly documentation changed.\n\n## Before you merge\n- x\n"
    body = work_body.new(spec, text, work_body.unread("only documentation changed"), proof)
    assert work_body.unread_left(body), body
    assert work_body.unread_left(work_body.add(body, spec, text, work_body.unread("small"), proof))

BUILT = {"files": {"README.md": "new\n"}, "answer": {"status": "done", "summary": "The README is new."}}
SMALL = {"files": {"src/a.py": "b\n", **TEST}, "answer": {"status": "done", "summary": "The app now has x."}, "resumed": {"status": "done", "summary": "The app now has x.", **PROOF}}
PAGE = {"files": {"web/a.js": lines(60), **TEST}, "answer": {"status": "done", "summary": "The page has x."}}


def chat_of(tmp_path, cfg, shot=False):
    c = Chat(tmp_path, cfg)
    write(c.app, {k: v for k, v in BASE.items() if k != "README.md"})
    c.git("add", "-A")
    c.git("commit", "-q", "-m", "checks")
    c.git("push", "-q", "origin", "HEAD:main")
    c.git("fetch", "-q")
    if shot:
        picture = c.place / "shot.png"
        picture.write_bytes(b"\x89PNG")
        proof = {**PROOF, "real_run": {**PROOF["real_run"], "screenshot": str(picture)}}
        c.cfg({**cfg, "impl-1": {**cfg["impl-1"], "resumed": {"status": "done", "summary": "The page has x.", **proof}}})
    return c


@pytest.mark.parametrize("built, path, shot, calls", [(BUILT, "documentation", False, ["impl-1"]), (SMALL, "small", False, ["impl-1", "impl-1+"]), (PAGE, "frontend", True, ["impl-1", "impl-1+"])],
                         ids=["documentation", "small", "frontend"])
def test_a_safe_change_opens_its_pr_with_no_review_agent(tmp_path, built, path, shot, calls):
    c = chat_of(tmp_path, {"impl-1": built}, shot)
    r = c.work()
    assert r["state"] == "pr", c.out
    assert c.labels() == calls and not c.security_calls()
    body = c.pr()["body"]
    assert "No reviewer read this change" in body and "agents read" not in body.lower()
    assert r["reviews"] and r["reviews"][0].startswith("- No reviewer read this change") and "Why: " in r["reviews"][0]
    assert not pr_proof.look(body, list(built["files"]), path == "frontend", False)[0], body
    record = json.loads((c.place / "path.json").read_text())
    assert record["path"] == path and record["commit"] == c.git("rev-parse", "HEAD") == c.pushed() and record["reason"] in body
    assert f"- Review path: {path}: {record['reason']}." in (c.place / "report.md").read_text()
    if path != "documentation":
        assert "python3 src/a.py" in body and c.all_calls()[1]["args"].count("--resume") == 1


def test_the_next_build_reviews_all_changes_from_main(tmp_path):
    c = chat_of(tmp_path, {"impl-1": BUILT})
    assert c.work()["state"] == "pr", c.out
    first = c.git("rev-parse", "HEAD")
    c.cfg({"impl-1": CODE, "review-1": CLEAN})
    r = c.work(TASK.replace("# The app says x", "# The app says y"))
    assert r["state"] == "pr", c.out
    review = [x for x in c.calls() if x["label"] == "review-1"][-1]
    base = json.loads((c.place / "state.json").read_text())["base"]
    assert base == c.git("rev-parse", "origin/main") != first and base in review["prompt"]
    assert len(c.security_calls()) == 1
    assert "This review read all changes of the PR" in c.pr()["body"] and "- Review 1: clean" in c.pr()["body"]
    assert "- Review path: full: an earlier build of this chat started an agent." in (c.place / "report.md").read_text()
    assert json.loads((c.place / "path.json").read_text())["commit"] == c.git("rev-parse", "HEAD")
    assert "reviewed" in json.loads((c.place / "work.json").read_text())


@pytest.mark.parametrize("answer, why", [
    ({"status": "done", "summary": "s"}, "not complete"),
    ({"status": "done", "summary": "s", **PROOF, "real_run": {"none": "nothing to run"}}, "no real run"),
    ({"status": "done", "summary": "s", **PROOF, "notes": [{"text": "src/a.py:1: open", "security": True}]}, "security note"),
], ids=["no proof", "no real run", "a security note"])
def test_a_builder_with_no_valid_proof_gets_the_full_review(tmp_path, answer, why):
    c = chat_of(tmp_path, {"impl-1": {**SMALL, "resumed": answer}, "review-1": CLEAN})
    assert c.work()["state"] == "pr", c.out
    assert c.labels() == ["impl-1", "impl-1+", "review-1"] and len(c.security_calls()) == 1
    record = json.loads((c.place / "path.json").read_text())
    assert record["path"] == "full" and why in record["reason"]
    assert "Separate agents read this change" in c.pr()["body"] and "No reviewer" not in c.pr()["body"]


def test_a_frontend_change_with_no_screenshot_gets_the_full_review(tmp_path):
    c = chat_of(tmp_path, {"impl-1": {**PAGE, "resumed": {"status": "done", "summary": "s", **PROOF}}, "review-1": CLEAN})
    c.work()
    assert c.labels() == ["impl-1", "impl-1+", "review-1"] and "screenshot" in json.loads((c.place / "path.json").read_text())["reason"]


def test_a_full_review_build_runs_the_same_agents(tmp_path):
    c = chat_of(tmp_path, {"impl-1": CODE, "review-1": CLEAN})
    assert c.work()["state"] == "pr", c.out
    assert c.labels() == ["impl-1", "review-1"] and len(c.security_calls()) == 1
    assert json.loads((c.place / "path.json").read_text())["path"] == "full"
