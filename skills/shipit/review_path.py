"""Decides if the change of a work chat build needs the review agents. A script decides, never an agent.

`decide` gives one path: documentation, frontend, small or full. Only `full` runs the reviewer and the security reviewer.
Each doubt, unknown value or failed command gives `full`.
"""

import html
import re
from pathlib import PurePosixPath

import automerge
import work_md
from contracts import session_env
from pr_body import SECRET
from repo_checks import passed, results
from repo_state import repo_state
from repo_tests import named
from run_record import read_json
from shell import run

DOCUMENTATION, FRONTEND, SMALL, FULL = "documentation", "frontend", "small", "full"
# A change with this many changed lines or more, without the lines of documentation and tests, is not small. In the saved first reviews of work chat builds,
# a finding was in 1 of 8 builds below 50 changed lines, in 6 of 9 builds from 50 to 199 lines, and in 44 of 48 builds from 200 lines.
# These numbers counted the lines of tests.
LIMIT_LINES = 50
NO_LIST = "no critical list"  # the key of automerge.critical(). Only a small change needs the list
SCRIPTS = (".js", ".jsx", ".ts", ".tsx")  # in these files, `onClick={save}` gives a function to the page. It is not a text that runs
# A template or a component puts data in a page on a server or in a browser. It gets the checks of a page and of server code.
TEMPLATES = (".ejs", ".hbs", ".handlebars", ".mustache", ".vue", ".svelte", ".astro", ".njk", ".jinja", ".jinja2", ".j2", ".twig", ".liquid", ".erb", ".php", ".pug", ".jade", ".tmpl", ".tpl",
             ".gohtml", ".jsp", ".cshtml", ".xhtml")
BROWSER = (".js", ".mjs", ".cjs", ".jsx", ".ts", ".mts", ".cts", ".tsx", ".css", ".html", ".htm", ".svg")
SETTING = re.compile(r"\.(config|conf)\.|^\.\w+rc\.|^(gulpfile|gruntfile|webpack|rollup|vite|vitest|karma|jest|babel|postcss|tailwind|esbuild|playwright|cypress|eslint|prettier|tsup)\b[.-]", re.IGNORECASE)
SERVER_NAME = re.compile(r"(^|[.+_-])(server|middleware)[.+_-]|^\+?route\.")
SERVER_FOLDERS = {"server", "api", "functions"}
# Code that only a server runs: a module of Node or of a database, a server directive, a server runtime or a route handler.
SERVER_CODE = re.compile(r"""(\bfrom\s+|\bimport\s*\(?\s*|require\(\s*)["'](node:[\w/]+|(express|fastify|koa|hono|fs|net|dgram|tls|dns|os|http|http2|https|child_process|cluster|worker_threads|vm|pg|postgres|mysql2?|sqlite3|better-sqlite3|mongodb|mongoose|redis|ioredis|knex|sequelize|typeorm|drizzle-orm|@prisma/client|ws)(/[\w/-]+)?)["']"""
                         r"""|["']use server["']|\bDeno\.|\bBun\.|process\.(env(?!\.NODE_ENV)|argv|exit)|\bexport\s+(async\s+)?(function\s+|const\s+)(GET|POST|PUT|PATCH|DELETE)\b""")
# A framework that runs components on the server. A component file then has no marker of server code.
SERVER_FRAMEWORK = re.compile(r'''"(next|nuxt|astro|gatsby|@remix-run/[\w-]+|@sveltejs/kit|@react-router/(dev|node|serve)|@angular/ssr|@tanstack/react-start|@builder\.io/qwik-city|@solidjs/start)"\s*:''')
ASYNC_COMPONENT = re.compile(r"\bexport\s+default\s+async\b")
LIBRARY_FOLDERS = {"vendor", "node_modules", "third_party", "third-party"}
LIBRARY_HEAD = re.compile(r"@license|@preserve|\bCopyright\b")
# A login, a password, a key, a token, a cookie or another secret. `key` alone is a key of the keyboard or of a list, so it needs a word before it. `localStorage` is not here.
# `(?-i:...)` reads a capital letter as the start of the next word: `logInfo(` is not a login, and `loginForm` is one.
SECRETS = re.compile(r"(?i)log[-_ ]?(in(?!(fo(?-i:(?![a-z]))|put|dex))|on|out(?!put))|logged[-_ ]?(in|out)|sign[-_ ]?(in(?!(?-i:g)|put)|out(?!put)|up)|auth(?!ors?(?![a-z]))|passw|passphrase|pwd|token|cookie|secret|"
                     r"credential|jwt|session[-_]?id|(api|priv(ate)?|master|access|client|signing|ssh|encryption|decryption|terminals?|pty|app|chat)[-_]?key|bearer")
# Changed lines that no reviewer must miss, by the kind of the file. A hit gives the full review.
PAGE_RISK = re.compile(r"""(?i:innerHTML|outerHTML|insertAdjacentHTML|srcdoc|dangerouslySetInnerHTML|v-html|\{@html|document\.write|\beval\(|new\s+Function|postMessage|onmessage|addEventListener\(\s*["']message|"""
                       r"""XMLHttpRequest|WebSocket|EventSource|sendBeacon|<script|<iframe|javascript:|\bimport\(|createElement\(\s*["'](script|iframe|img|link|form)|new\s+Image\b|window\.open\(|\.src\s*=|\.action\s*=|location(\.href)?\s*=(?!=)|"""
                       r"""\.href\s*=(?!=)|location\.(assign|replace)\(|\.html\(|createContextualFragment|setHTMLUnsafe|\|\s*safe\b|\{\{\{|<%-|autoescape\s+(false|off))"""
                       r"""|(?<![\w$.-])(?i:on[a-z]+)=["']|\bfetch\((?!\s*["'`]/(?!/))|(https?:|wss?:)//(?!www\.w3\.org)"""
                       # an attribute that can be a link or a script (a name in a variable, a URL or `on...`), a URL of JSX in braces, and code from a text
                       r"""|\bsetAttribute(NS)?\(\s*(?!["'`](?!on|href|src|action|formaction|xlink|data["'`])[\w-]+["'`]\s*,)"""
                       r"""|(?<![\w$.-])(?i:href|src|action|formaction|xlinkhref)\s*=\s*\{|(?<![\w$])Function\s*\(""")
HANDLER = re.compile(r"""<[A-Za-z][^>]*[\s/"'](?i:on[a-z]+)\s*=""")  # an event handler on the line of its tag
SCRIPT_HANDLER = re.compile(HANDLER.pattern + r"(?!\s*\{)")
PAGES = (".html", ".htm", ".svg")  # a tag can go over more than one line, and each value of a handler is a script
PAGE_HANDLER = re.compile(r"(?<![\w$.?&-])(?i:on[a-z]+)\s*=")
# A text in a script file, on a line with no tag. With no space at `=`, or with a quoted value, it can be an attribute and not a line of the code.
ANY_TEXT_HANDLER = re.compile(r"""(?<![\w$.?&-])(?i:on[a-z]+)(=(?![=>])|\s*=\s*["'`])""")
TEXT_HANDLER = re.compile(r"""(?<![\w$.?&-])(?i:on[a-z]+)(=(?![{=>])|\s*=\s*["'`])""")  # in SCRIPTS, `{` starts a value of the code
# A template can also put data in the page with no escape in these forms. `{!!` is not in PAGE_RISK: `{!!open && x}` is usual in React.
TEMPLATE_RISK = re.compile(r"\{!!|<%==|!\{|set:html|html_safe|\braw\b")
SERVER_RISK = re.compile(r"""\b(SELECT|DELETE)\b.*\bFROM\b|\bINSERT\s+INTO\b|\bUPDATE\b.*\bSET\b|(?i:\bexecute(many)?\(|\bquery\(|\bopen\(|\bPath\(|os\.path|sendfile|send_file|send_from_directory|redirect|"""
                         r"""requests\.|urlopen|urllib|httpx|socket|\bfetch\(|@\w+(\.\w+)?\.(route|get|post|put|patch|delete)\b|permission|is_?admin|\brole\b|\bowner|user_?id|forbid|\b40[13]\b|"""
                         # request forgery, other origins, certificates, signatures and escapes. A removed line counts too
                         r"""csrf|xsrf|cors|allow_?origin|allow_?credentials|access-control|check_?hostname|cert_(none|optional)|unverified|insecureskipverify|rejectunauthorized|"""
                         r"""hmac|compare_digest|timingsafeequal|signature|escape|sanitiz|content-security-policy|x-frame-options|samesite|httponly|allowed_hosts)|"""
                         # a command, data that becomes an object, an archive or a template that can run code
                         r"""yaml\.(unsafe_|full_)?load(_all)?\(|marshal\.loads?\(|Marshal\.load|unserialize\(|readObject\(|ObjectInputStream|jsonpickle|cPickle|\bdill\.|(joblib|torch)\.load\(|"""
                         r"""extractall\(|unpack_archive\(|zip\.OpenReader|tar\.NewReader|os\.(Create|WriteFile)\(|render_template_string|from_string\(|\bTemplate\(|Markup\(|template\.HTML\(|\|\s*safe\b|autoescape\s+(false|off)|"""
                         r"""exec\.Command|\b(system|popen|spawn|spawnSync|execFile|execSync|execFileSync|shell_exec|passthru|instance_eval|class_eval)\(|vm\.runIn|ProcessBuilder|Runtime\.getRuntime|Command::new""")
TEST_RISK = re.compile(r"""urlopen\(|\brequests\.\w+\(|\bhttpx\.|\bsocket\.|\bfetch\(|XMLHttpRequest|new\s+WebSocket""")
TEST_RULES = ("data deletion", "security setting")  # the rules of automerge.LINES that also count in a test file: a test runs on a computer
# A file below docs/ that a browser opens can run a script, or load one.
ACTIVE = re.compile(r"""(?i)<([\w-]+:)?script|<iframe|<object|<embed|<foreignObject|javascript:|(?<=[\s/"'])on[a-z]+\s*=|\bsrc\s*=\s*["']?(https?:)?//|<link[^>]+href\s*=\s*["']?(https?:)?//""")

def decide(wt, place, spec, base, main, push, repo, find_pr):
    """(the path, why in plain words) for the commit at HEAD, which stays the same. base: the commit that the build started from. main: the name of main on GitHub."""
    try:
        before = repo_state(wt)  # the commit that the script reads. A check of the repo runs code of the change, and it must not change what is pushed
        if set(before) - {"HEAD", "the branch"}:
            return FULL, "the folder has changes that are not committed"
        chosen = _decide(wt, place, spec, base, before["HEAD"], f"origin/{main}", push, repo, find_pr)
        if repo_state(wt) != before:
            return FULL, "the commit or the folder changed during the checks of the repo"
        return chosen
    except Exception as e:  # also shell.Stop: a command failed
        return FULL, f"the script could not decide ({type(e).__name__})"


def git(wt, *args):
    return run("git", *args, cwd=wt)  # a command that fails raises Stop


def _decide(wt, place, spec, base, head, main, push, repo, find_pr):
    if (place / "work.json").exists() or any((read_json(p) or {"agents": True}).get("agents") for p in place.glob("run-*/state.json")):
        return FULL, "an earlier build of this chat started an agent"
    if not repo:
        return FULL, "the repo has no GitHub"
    if work_md.pr(spec) or work_md.merges_main(spec):
        return FULL, "the instructions correct a PR or merge main"
    git(wt, "fetch", "-q", "origin", main.removeprefix("origin/"))
    if base != git(wt, "merge-base", main, head):
        return FULL, "the build did not start at main"
    if git(wt, "ls-remote", "origin", f"refs/heads/{push}") or find_pr(push):
        return FULL, "the branch is on GitHub or has an open PR"
    files, patch = automerge.changes(wt, base, head)
    if not files or "diff --git " not in patch:
        return FULL, "the script could not read the change"
    if any(line.startswith("diff --git ") and line not in headers(files) for line in patch.split("\n")):  # git writes some names with quotes and escapes
        return FULL, "the script cannot read a file name in the change"
    if binary := [f for f, n in files.items() if n is None]:
        return FULL, f"a binary file changed ({binary[0]})"
    listed = git(wt, "ls-tree", "--name-only", main, "--", automerge.LIST)
    hits = automerge.critical(files, patch, git(wt, "show", f"{main}:{automerge.LIST}") if listed else None)
    named_hits = "; ".join(f"{rule} ({where})" for rule, where in hits.items() if rule != NO_LIST)
    if named_hits:
        return FULL, f"the change is critical: {named_hits}"
    if where := next((path for path, line in changed_lines(patch, files) if line.startswith("+") and SECRET.search(line[1:])), ""):
        return FULL, f"the change touches a login, a key, a token or another secret ({where})"
    others = [f for f in files if not automerge.PLAIN.match(f)]
    if where := next((f for f in files if f not in others and f.endswith((".html", ".svg")) and active(text_of(wt, base, head, f))), ""):
        return FULL, f"a document can run or load a script ({where})"
    if not others:
        if problem := check(wt, needed=False):
            return FULL, problem
        return DOCUMENTATION, "only documentation changed"
    if where := secret(files, patch):
        return FULL, f"the change touches a login, a key, a token or another secret ({where})"
    tests = [f for f in others if automerge.TEST.search(f)]
    index = bool(git(wt, "ls-tree", "--name-only", main, "--", "index.html"))
    product = [f for f in others if f not in tests]
    lines = sum(files[f] for f in product)
    browser_only = {f for f in product if frontend(wt, base, head, f, index)}
    if product and len(browser_only) == len(product):
        path, why = FRONTEND, "only frontend files, documentation and tests changed"
    elif lines >= LIMIT_LINES:
        return FULL, f"the change is not only frontend, and it has {lines} changed lines without documentation and tests (a small change has fewer than {LIMIT_LINES})"
    elif NO_LIST in hits:
        return FULL, f"the change is not only frontend, and main has no {automerge.LIST}"
    else:
        path, why = SMALL, f"the change is small: {lines} changed lines without documentation and tests (the limit is {LIMIT_LINES})"
    pages = [f for f in product if f.lower().endswith(PAGES + TEMPLATES)]  # the whole text: a change can complete a link that goes over two lines
    if where := risk(patch, files, others, browser_only) or next((f for f in pages if script_url(text_of(wt, base, head, f))), ""):
        return FULL, f"the change has a line that a reviewer must read ({where})"
    code = any(not automerge.TEXT.search(f) for f in files)
    if code and not any(git(wt, "ls-tree", "--name-only", head, "--", f":(top){f}") for f in tests):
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
    return next((path for path, line in changed_lines(patch, files) if not automerge.PLAIN.match(path) and (SECRETS.search(line[1:]) or SECRET.search(line[1:]))), "")


def active(text):
    """True when a browser can run or load a script from this document. It reads an entity as its character."""
    return bool(ACTIVE.search(text) or ACTIVE.search(html.unescape(text))) or script_url(text)


def script_url(text):
    """True for a `javascript:` URL, also with an entity, a tab or a line end in it. A browser reads each one."""
    return "javascript:" in re.sub(r"[\x00-\x1f]", "", html.unescape(text)).lower()


def headers(files):
    """{the line that starts the diff of a file: the file}. A name can hold ` b/`, so the line is not split."""
    return {f"diff --git a/{f} b/{f}": f for f in files}


def changed_lines(patch, files):
    """(the file, the line with its + or -) for each changed line."""
    names, path, body = headers(files), "", False
    for line in patch.split("\n"):
        if line.startswith("diff --git "):
            path, body = names[line], False
        elif line.startswith("@@"):
            body = True
        elif body and line[:1] in ("+", "-"):
            yield path, line


def risk(patch, files, others, browser_only):
    """The first file of `others` with a changed line that needs a reviewer, or "". browser_only: the files that only a browser runs."""
    for path, line in changed_lines(patch, files):
        if path not in others or automerge.TEXT.search(path):
            continue
        name, texts = path.lower(), [line[1:]]
        if automerge.TEST.search(path):
            patterns = [TEST_RISK, *(re.compile(automerge.LINES[rule]) for rule in TEST_RULES)]
        elif name.endswith(TEMPLATES):
            patterns = [PAGE_RISK, PAGE_HANDLER, TEMPLATE_RISK, SERVER_RISK]
            texts.append(html.unescape(line[1:]))
        elif name.endswith(BROWSER):
            patterns = [PAGE_RISK]
            if name.endswith(PAGES):
                patterns.append(PAGE_HANDLER)
                texts.append(html.unescape(line[1:]))
            elif name.endswith(SCRIPTS):
                patterns += [SCRIPT_HANDLER, TEXT_HANDLER]
            elif name.endswith(".css"):
                patterns.append(HANDLER)
            else:  # .mjs, .cjs, .mts, .cts
                patterns += [HANDLER, ANY_TEXT_HANDLER]
            if path not in browser_only:  # a server can run it
                patterns.append(SERVER_RISK)
        else:
            patterns = [SERVER_RISK]
        if any(p.search(text) for p in patterns for text in texts):
            return path
    return ""


def text_of(wt, base, head, path):
    """The text of a file at head, or at base when the change removed it."""
    commit = head if git(wt, "ls-tree", "--name-only", head, "--", f":(top){path}") else base
    return git(wt, "show", f"{commit}:{path}")


def frontend(wt, base, head, path, index):
    """True for a file that only a browser runs. index: the repo has index.html at its root on main."""
    p = PurePosixPath(path)
    folders, name = p.parts[:-1], p.name
    if p.suffix.lower() not in BROWSER or not ("web" in folders or (index and (path == "index.html" or path.startswith("src/")))):
        return False
    if SETTING.search(name) or SERVER_NAME.search(name) or SERVER_FOLDERS & set(folders) or LIBRARY_FOLDERS & set(folders) or ".min." in name:
        return False
    commit = head if git(wt, "ls-tree", "--name-only", head, "--", f":(top){path}") else base
    text = git(wt, "show", f"{commit}:{path}")
    if SERVER_CODE.search(text) or ASYNC_COMPONENT.search(text) or LIBRARY_HEAD.search(text[:2000]):
        return False
    if p.suffix.lower() not in PAGES + (".css",):
        packages = [f":(top){folder / 'package.json'}" for folder in p.parents]
        if any(SERVER_FRAMEWORK.search(git(wt, "show", f"{commit}:{f}")) for f in git(wt, "ls-tree", "--name-only", "--full-tree", commit, "--", *packages).split("\n") if f):
            return False
    beside = git(wt, "ls-tree", "--name-only", commit, "--", f":(top){p.parent}/").split("\n")  # a copied library has its license beside it: xterm-LICENSE.txt
    return not any((m := re.match(r"(.+)-LICENSE", PurePosixPath(f).name)) and (p.stem == m[1] or p.stem.startswith(f"{m[1]}-")) for f in beside)
