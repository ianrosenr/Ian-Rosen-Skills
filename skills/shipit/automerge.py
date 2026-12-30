"""Decides if shipit can merge the PR of an item without the owner. wave.py uses it, and the reviewer: python3 automerge.py <base>

The command prints `critical: <rule> (<where>); ...` or `not critical` for `<base>...HEAD`.
A PR can merge alone only when `reasons()` finds nothing. Each doubt, missing field or unknown value is a reason, so the owner reviews.
The critical list is PATHS and LINES here, and `.github/shipit-critical.txt` on main of the app repo: one path pattern per line, then
a space and why. A repo without that file never merges alone. The file is under .github/, so a PR that changes it is critical.
"""

import json
import re
import subprocess
import sys
from fnmatch import fnmatchcase
from pathlib import Path

from run_record import read_json

LIST = ".github/shipit-critical.txt"
SIZE = 300  # changed code lines. Above it, an agent review finds few real defects
NOT_REVIEWED = ("plan.md", "IMPLEMENTME.md")  # shipit changes them after the last review (build.py). reasons() checks plan.md itself

# A changed path that matches makes the PR critical. `*` also matches `/`. A README.md never matches.
PATHS = {
    "deploy or CI": [".github/*", "deploy/*", "*Dockerfile*", "*compose*.y*ml", "*.sh", "*Makefile", "*justfile", "bin/*", "*/bin/*", "terraform/*", "*.tf", "k8s/*", "helm/*", "*.pre-commit-config.yaml", "*.gitmodules", "*.gitattributes", "docs/hosting.md"],
    "test settings": ["*conftest.py", "*pytest.ini", "*tox.ini", "*setup.cfg", "*noxfile.py"],  # they can skip a test, so "CI passed" proves nothing
    "secret or login": ["*tokens.yaml", "*.env", "*.env.*", "*secret*", "*credential*"],
    "database migration": ["migrations/*", "*/migrations/*", "*alembic/*"],
    "agent permissions": [".claude/*", "*/.claude/*", ".codex/*", "*/.codex/*", "*AGENTS.md", "*CLAUDE.md", "*SKILL.md", "skills/*", "agents/*", "*/agents/*", "hooks/*", "*/hooks/hooks.json", ".claude-plugin/*", ".new-repo.json", "*.mcp.json",
                          "docs/outside-systems.md"],  # it holds commands that agents run
    "library change": ["*pyproject.toml", "*setup.py", "*.lock", "*package.json", "*package-lock.json", "*pnpm-lock.yaml", "*requirements*.txt", "*.npmrc", "*go.mod", "*go.sum", "*cargo.toml"],
    "changed decision": ["docs/adr/*", "docs/decisions-log.md", "docs/decisions.md"],
}
# An added or removed line of a code file that matches makes the PR critical.
LINES = {
    "data deletion": r"(?i)\bdelete\s+from\b|\bdrop\s+(table|column|index|database|schema|view)\b|\btruncate\b|unlink(sync)?\(|rmtree\(|rmdir(sync)?\(|rmsync\(|\b(os|fs)\.remove\(|removedirs\(|\.rm\(|\.delete\(|delete_?many\(|drop_all\(|\brm\b.{0,6}-[a-z]*r|op\.drop_|\balter\s+table\b.*\bdrop\b",
    "secret or login": r"(?i)authorization|\bbearer\b|api[_-]?key|\bsecret|passw|credential|set-cookie|oauth|_TOKEN\b",
    "security setting": r"subprocess|child_process|os\.system|os\.popen|pickle|\beval\(|\bexec\(|shell\s*=|verify\s*=|trust_env|follow_redirects|max_redirects|--permission-mode|--tools|--allowedTools|(?i:dangerously)",
    "paid call": r"(?i)apify|anthropic|api\.x\.com|api\.twitter\.com|openai",
}
REMOVED = {"changed limit": r"\b(MAX_[A-Z0-9_]+|[A-Z0-9_]+_(LIMIT|TIMEOUT|MAX|BYTES))\s*="}  # removed lines only
COMMENT = re.compile(r"\s*(#([\s!]|$)|//)")  # `#run = ...` is code in JavaScript
PY_COMMENT = re.compile(r"\s*#")  # `//` is a division in Python
TEST = re.compile(r"(^|/)tests?/|\.test\.[tj]sx?$")  # a file src/test_x.py can be real code
TEXT = re.compile(r"^docs/.*\.(md|html|svg|d2)$|\.md$")
PLAIN = re.compile(r"^(?!docs/(adr/|(decisions|hosting|outside-systems)\.md$))((.*/)?README\.md|CHANGELOG\.md|docs/.*\.(md|html|svg|d2))$")  # text whose fix needs no second review. A decision, a hosting fact and a command that agents run are not plain text
TEXT_FIX = "clean after round 1 (text fix)"  # the result of a build whose fix needed no second review
FAILED = {"FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE", "STALE"}


def git(cwd, *args):
    """The output of a local git command, or None when it fails."""
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True)  # bytes: text mode makes a line end of a lone \r, and hides the code after it
    return r.stdout.decode(errors="replace") if r.returncode == 0 else None


def changes(cwd, base, head):
    """({path: changed lines, or None for a binary file}, patch) between two commits. A moved file counts as its old and its new path."""
    files = {}
    for row in (git(cwd, "diff", "--no-renames", "--ignore-submodules=none", "--numstat", "-z", base, head) or "").split("\0"):
        if row:
            added, deleted, path = row.split("\t", 2)
            files[path] = None if added == "-" else int(added) + int(deleted)
    return files, git(cwd, "diff", "--no-renames", "--no-ext-diff", "--ignore-submodules=none", "--no-textconv", "--submodule=short", "--src-prefix=a/", "--dst-prefix=b/", "--no-color", "--unified=0", base, head) or ""


def critical(files, patch, extra):
    """{rule: where}. extra: the text of LIST on main, or None when the repo has none."""
    hits = {}
    rules = [(rule, g) for rule, globs in PATHS.items() for g in globs]
    if extra is None:
        hits["no critical list"] = f"main has no {LIST}"
    else:
        for row in (r.strip() for r in extra.lstrip("\ufeff").splitlines()):
            if not row or row.startswith("#"):
                continue
            why = (re.split(r"\s{2,}|\t", row, maxsplit=1) + [""])[1] or "critical in this repo"
            # One space can be in a path or before the reason, so each reading counts: the first word, the part before 2 spaces, the full line.
            for glob in {row.split()[0], re.split(r"\s{2,}|\t", row, maxsplit=1)[0], row}:
                glob = re.sub(r"^\.?/", "", glob)  # `./src/` and `/src/` mean the folder src
                rules.append((why, glob + "*" if glob.endswith("/") else glob))
    for path, lines in files.items():
        if Path(path).name == "README.md":
            continue
        for rule, glob in rules:
            if fnmatchcase(path.lower(), glob.lower()):
                hits.setdefault(rule, path)
        if lines is None and not TEXT.search(path):
            hits.setdefault("binary file", path)
    path, body = "", False
    for line in patch.split("\n"):  # not splitlines(): it also splits at a form feed or a lone \r
        if line.startswith("diff --git "):
            path, body = line.split(" b/", 1)[-1], False
        elif line.startswith("@@"):
            body = True
        elif not body:
            if re.match(r"(old|new) mode|new file mode 1([26]0000|00755)|index \S+ 1[26]0000", line):  # also a link to another file or repo
                hits.setdefault("file mode", path)
        elif line[:1] in ("+", "-") and not (TEST.search(path) or TEXT.search(path) or ((PY_COMMENT if path.endswith(".py") else COMMENT).match(line[1:]) and "\r" not in line[1:-1])):
            for rule, pattern in [*LINES.items(), *(REMOVED.items() if line[0] == "-" else ())]:
                if re.search(pattern, line[1:]):
                    hits.setdefault(rule, path)
    return hits


def ci_state(checks):
    """"pass", "failed" or "pending", from `statusCheckRollup`. No check is pending: GitHub has not started it, or there is no CI."""
    results = [c.get("conclusion") or c.get("state") or "" for c in checks or []]
    if any(r in FAILED for r in results):
        return "failed"
    return "pass" if "SUCCESS" in results and all(r in ("SUCCESS", "NEUTRAL", "SKIPPED") for r in results) else "pending"


def same_code(cwd, seen, head, main="origin/main"):
    """True when `head` is the reviewed commit `seen` merged with main, with no other change. It compares whole files, so a moved line counts."""
    if git(cwd, "merge-base", "--is-ancestor", seen, head) is None:
        return False
    r = subprocess.run(["git", "merge-tree", "--write-tree", "--name-only", "--no-messages", "-z", main, seen], cwd=cwd, capture_output=True)
    tree, *conflicts = r.stdout.decode(errors="replace").strip("\0").split("\0")
    if r.returncode not in (0, 1) or not re.fullmatch(r"[0-9a-f]{40,64}", tree) or set(conflicts) - set(NOT_REVIEWED):
        return False  # a conflict in a code file: a person solved it, and no reviewer read the result
    names = git(cwd, "diff", "--no-renames", "--no-ext-diff", "--ignore-submodules=none", "--name-only", "-z", tree, head)
    return names is not None and set(names.strip("\0").split("\0")) - {""} <= set(NOT_REVIEWED)


def last_review(run_dir):
    """The JSON of the last review, or {}."""
    try:
        files = sorted(Path(run_dir).glob("review-[0-9].json"))
        review = json.loads(files[-1].read_text()) if files else {}
        return review if isinstance(review, dict) else {}
    except ValueError:
        return {}


def only_docs_findings(review):
    """True when each finding is about text for people. The reviewer gives the type, and the path must agree: a doubt means one more review."""
    found = review.get("findings") or []
    return bool(found) and all(f.get("type") == "docs" and PLAIN.match(re.sub(r":\d+(-\d+)?$", "", str(f.get("where")))) for f in found)


def text_fix(review, fix, files):
    """True when the fix of round 1 needs no second review: only docs findings, nothing disputed, and only plain text changed."""
    return only_docs_findings(review) and not fix.get("disputed") and bool(files) and all(PLAIN.match(f) for f in files)


def text_fix_head(cwd, run_dir, review):
    """The commit after a text fix that no reviewer read, or "". It checks the rule of the build again, from the reviewed commit."""
    state = read_json(Path(run_dir) / "state.json") or {}
    head, seen = str(state.get("built") or ""), str(review.get("head") or "")
    fix = next((f for name in ("impl-2b", "impl-2") if (f := read_json(Path(run_dir) / f"{name}.json"))), None)
    if fix is None or not all(re.fullmatch(r"[0-9a-f]{40}", c) for c in (head, seen)) or git(cwd, "merge-base", "--is-ancestor", seen, head) is None:
        return ""
    names = git(cwd, "diff", "--no-renames", "--no-ext-diff", "--ignore-submodules=none", "--name-only", "-z", seen, head)
    return head if names is not None and text_fix(review, fix, [n for n in names.split("\0") if n]) else ""


def review_reasons(review, result, code):
    """Why the review does not prove that the PR is good. code: the PR changes more than text."""
    out = []
    if review.get("verdict") != "clean" or review.get("findings"):
        out.append("the last review is not clean, or a text fix came after it")
    if result not in ("clean after round 1", "clean after round 2"):
        out.append(f"the result of the run is: {result or 'not known'}")
    owner = review.get("owner_review")
    if not isinstance(owner, dict) or owner.get("needed") != "no" or not owner.get("reason"):
        why = owner.get("reason") if isinstance(owner, dict) else ""
        out.append(f"the reviewer asks for you: {why or 'it gave no answer'}")
    proof = [p for p in review.get("proof") or [] if not (isinstance(p, dict) and p.get("kind") == "docs")]  # docs: the item changes only text
    if code and not proof:
        out.append("no proof")
    for p in proof:
        if not isinstance(p, dict):
            out.append("not fully proven: the proof has a wrong form")
        elif p.get("kind") not in ("run", "test") or not p.get("output") or not p.get("fails_without"):
            out.append(f"not fully proven: {str(p.get('item'))[:80]}")
    return out


def proof_gaps(review):
    """[[the result, why its proof is not full, the command that the owner can run or ""]] for the terminal of the owner."""
    return [[str(p.get("item")), str(p.get("why") or "the reviewer gave no reason") if p.get("kind") not in ("run", "test") else "it ran, but no test was shown to fail without the change",
             str(p.get("command") or "") if p.get("kind") not in ("run", "test") else ""]
            for p in review.get("proof") or [] if isinstance(p, dict) and p.get("kind") != "docs" and not (p.get("kind") in ("run", "test") and p.get("output") and p.get("fails_without"))]


def reasons(cwd, pr, run_dir, result, plan_ok):
    """Why the owner must review this PR. An empty list: shipit can merge it. pr: the JSON of `gh pr view`. plan_ok: plan.md changes only the check of this item."""
    head, out = pr["headRefOid"], []
    files, patch = changes(cwd, "origin/main", head)
    out += [f"{rule} ({where})" for rule, where in critical(files, patch, git(cwd, "show", f"origin/main:{LIST}")).items()]
    code = sum(n or 0 for f, n in files.items() if not TEST.search(f) and not TEXT.search(f))
    only_text = all(TEXT.search(f) for f in files)
    if not files:
        out.append("the PR changes nothing")
    if code > SIZE:
        out.append(f"large: {code} changed code lines")
    if not only_text and not any(TEST.search(f) and git(cwd, "cat-file", "-e", f"{head}:{f}") is not None for f in files):
        out.append("no test changed")
    if not plan_ok:
        out.append("plan.md changes more than the check of this item")
    review = last_review(run_dir)
    seen = str(review.get("head") or "")
    if only_text and result == TEXT_FIX and (fixed := text_fix_head(cwd, run_dir, review)):
        review, result, seen = {**review, "verdict": "clean", "findings": []}, "clean after round 1", fixed
    out += review_reasons(review, result, not only_text)
    if not only_text and "verdict" not in (read_json(Path(run_dir) / "security-1.json") or {}):
        out.append("the security review did not run")
    if not re.fullmatch(r"[0-9a-f]{40}", seen) or not same_code(cwd, seen, head):
        out.append("the code is not the code that the reviewer read")
    if pr.get("isDraft") or pr.get("baseRefName") != "main":
        out.append("a draft, or not a PR to main")
    if any(label["name"].lower().replace(" ", "-") == "owner-review" for label in pr.get("labels") or []):
        out.append("label owner-review")
    if pr.get("reviews") or any(MARK not in c.get("body", "") for c in pr.get("comments") or []):
        out.append("the PR has a comment or a review")
    if ci_state(pr.get("statusCheckRollup")) != "pass":
        out.append("the checks did not pass")
    if pr.get("mergeStateStatus") != "CLEAN":
        out.append(f"GitHub does not allow the merge now ({pr.get('mergeStateStatus')})")
    if git(cwd, "merge-base", "--is-ancestor", "origin/main", head) is None:
        out.append("the branch does not have the newest main")
    return out


MARK = "<!-- shipit auto-merge -->"  # in each comment of shipit, so it does not count as a comment of a person


if __name__ == "__main__":
    start = (git(".", "merge-base", sys.argv[1], "HEAD") or "").strip()
    if not start:
        sys.exit(f"not a commit: {sys.argv[1]}")
    found = critical(*changes(".", start, "HEAD"), git(".", "show", f"origin/main:{LIST}"))
    print("critical: " + "; ".join(f"{rule} ({where})" for rule, where in found.items()) if found else "not critical")
