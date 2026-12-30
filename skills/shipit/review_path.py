"""Decides if the change of a work chat build needs the review agents. A script decides, never an agent.

`decide` gives one path: documentation, frontend, small or full. Only `full` runs the reviewer and the security reviewer.
Each doubt, unknown value or failed command gives `full`.
"""

import re
from pathlib import PurePosixPath

import automerge
import work_md
from contracts import session_env
from pr_body import SECRET
from repo_checks import passed, results
from repo_tests import named
from run_record import read_json
from shell import run

DOCUMENTATION, FRONTEND, SMALL, FULL = "documentation", "frontend", "small", "full"
# A change with this many changed lines or more, without the lines of documentation, is not small. In the saved first reviews of work chat builds,
# a finding was in 1 of 8 builds below 50 changed lines, in 6 of 9 builds from 50 to 199 lines, and in 44 of 48 builds from 200 lines.
LIMIT_LINES = 50
NO_LIST = "no critical list"  # the key of automerge.critical(). Only a small change needs the list
BROWSER = (".js", ".mjs", ".cjs", ".jsx", ".ts", ".mts", ".cts", ".tsx", ".css", ".html", ".htm", ".svg")
SETTING = re.compile(r"\.config\.|^\.\w+rc\.")
SERVER_NAME = re.compile(r"(^|[.+])(server|middleware)\.")
SERVER_FOLDERS = {"server", "api", "functions"}
SERVER_CODE = re.compile(r"""(\bfrom\s+|\bimport\s+|require\(\s*)["'](node:[\w/]+|express|fastify|koa|fs|http|https|child_process)["']""")
LIBRARY_FOLDERS = {"vendor", "node_modules", "third_party", "third-party"}
LIBRARY_HEAD = re.compile(r"@license|@preserve|\bCopyright\b")
# A login, a password, a key, a token, a cookie or another secret. `key` alone is a key of the keyboard or of a list, so it needs a word before it. `localStorage` is not here.
SECRETS = re.compile(r"(?i)log[-_ ]?[io]n(?![a-z])|logged[-_ ]?in|logout|sign[-_ ]?(in|out|up)(?![a-z])|auth(?!ors?(?![a-z]))|passw|passphrase|token|cookie|secret|credential|jwt|"
                     r"session[-_]?id|(api|private|access|client|signing|ssh|encryption|terminals?|pty|app|chat)[-_]?key|bearer")


def decide(wt, place, spec, base, main, push, repo, find_pr):
    """(the path, why in plain words) for the commit at HEAD. base: the commit that the build started from. main: the name of main on GitHub."""
    try:
        return _decide(wt, place, spec, base, f"origin/{main}", push, repo, find_pr)
    except Exception as e:  # also shell.Stop: a command failed
        return FULL, f"the script could not decide ({type(e).__name__})"


def git(wt, *args):
    return run("git", *args, cwd=wt)  # a command that fails raises Stop


def _decide(wt, place, spec, base, main, push, repo, find_pr):
    if (place / "work.json").exists() or any((read_json(p) or {"agents": True}).get("agents") for p in place.glob("run-*/state.json")):
        return FULL, "an earlier build of this chat started an agent"
    if not repo:
        return FULL, "the repo has no GitHub"
    if work_md.pr(spec) or work_md.merges_main(spec):
        return FULL, "the instructions correct a PR or merge main"
    git(wt, "fetch", "-q", "origin", main.removeprefix("origin/"))
    if base != git(wt, "merge-base", main, "HEAD"):
        return FULL, "the build did not start at main"
    if git(wt, "ls-remote", "origin", f"refs/heads/{push}") or find_pr(push):
        return FULL, "the branch is on GitHub or has an open PR"
    files, patch = automerge.changes(wt, base, "HEAD")
    if not files or "diff --git " not in patch:
        return FULL, "the script could not read the change"
    if binary := [f for f, n in files.items() if n is None]:
        return FULL, f"a binary file changed ({binary[0]})"
    listed = git(wt, "ls-tree", "--name-only", main, "--", automerge.LIST)
    hits = automerge.critical(files, patch, git(wt, "show", f"{main}:{automerge.LIST}") if listed else None)
    named_hits = "; ".join(f"{rule} ({where})" for rule, where in hits.items() if rule != NO_LIST)
    if named_hits:
        return FULL, f"the change is critical: {named_hits}"
    others = [f for f in files if not automerge.PLAIN.match(f)]
    if not others:
        if problem := check(wt, needed=False):
            return FULL, problem
        return DOCUMENTATION, "only documentation changed"
    if where := secret(files, patch):
        return FULL, f"the change touches a login, a key, a token or another secret ({where})"
    tests = [f for f in others if automerge.TEST.search(f)]
    index = bool(git(wt, "ls-tree", "--name-only", main, "--", "index.html"))
    front = [f for f in others if f not in tests]
    lines = sum(files[f] for f in others)
    if front and all(frontend(wt, base, f, index) for f in front):
        path, why = FRONTEND, "only frontend files, documentation and tests changed"
    elif lines >= LIMIT_LINES:
        return FULL, f"the change is not only frontend, and it has {lines} changed lines (a small change has fewer than {LIMIT_LINES})"
    elif NO_LIST in hits:
        return FULL, f"the change is not only frontend, and main has no {automerge.LIST}"
    else:
        path, why = SMALL, f"the change is small: {lines} changed lines without documentation (the limit is {LIMIT_LINES})"
    code = any(not automerge.TEXT.search(f) for f in files)
    if code and not any(git(wt, "ls-tree", "--name-only", "HEAD", "--", f":(top){f}") for f in tests):
        return FULL, "code changed, and no test changed"
    if problem := check(wt, needed=True, tests=code):
        return FULL, problem
    return path, f"{why}, nothing critical was found, and the checks of the repo passed"


def check(wt, needed, tests=False):
    """Run the checks of the repo. needed: at least one check must run. tests: the repo must have a test command. Return what is wrong, or ""."""
    file = wt / "AGENTS.md"
    command = named(file.read_text() if file.exists() else "", "Test command")
    if tests and not command:
        problem = "the repo has no test command"
    else:
        codes = []
        results(wt, command, session_env("reviewer-round1"), codes)
        good = passed(codes) is True if needed else passed(codes) is not False and None not in codes
        problem = "" if good else "a check of the repo failed or did not run"
    return problem


def secret(files, patch):
    """Where the change touches a login or a secret, or "". Documentation does not count."""
    others = [f for f in files if not automerge.PLAIN.match(f)]
    if hit := next((f for f in others if SECRETS.search(f)), ""):
        return hit
    path, body = "", False
    for line in patch.split("\n"):
        if line.startswith("diff --git "):
            path, body = line.split(" b/", 1)[-1], False
        elif line.startswith("@@"):
            body = True
        elif body and line[:1] in ("+", "-") and not automerge.PLAIN.match(path) and (SECRETS.search(line[1:]) or SECRET.search(line[1:])):
            return path
    return ""


def frontend(wt, base, path, index):
    """True for a file that only a browser runs. index: the repo has index.html at its root on main."""
    p = PurePosixPath(path)
    folders, name = p.parts[:-1], p.name
    if p.suffix.lower() not in BROWSER or not ("web" in folders or (index and (path == "index.html" or path.startswith("src/")))):
        return False
    if SETTING.search(name) or SERVER_NAME.search(name) or SERVER_FOLDERS & set(folders) or LIBRARY_FOLDERS & set(folders) or ".min." in name:
        return False
    commit = "HEAD" if git(wt, "ls-tree", "--name-only", "HEAD", "--", f":(top){path}") else base
    text = git(wt, "show", f"{commit}:{path}")
    if SERVER_CODE.search(text) or LIBRARY_HEAD.search(text[:2000]):
        return False
    beside = git(wt, "ls-tree", "--name-only", commit, "--", f":(top){p.parent}/").split("\n")  # a copied library has its license beside it: xterm-LICENSE.txt
    return not any((m := re.match(r"(.+)-LICENSE", PurePosixPath(f).name)) and (p.stem == m[1] or p.stem.startswith(f"{m[1]}-")) for f in beside)
