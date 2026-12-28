#!/usr/bin/env python3
"""Puts the proof of a change in the text of its PR, and checks the text of a PR for proof.

    pr_proof.py write <text.md> [<proof.json>]   write the section `## Proof` in text.md, then check it. Only documentation changed -> give no JSON
    pr_proof.py check <PR number or URL>         check the text that is on GitHub now. Run it in the folder of the branch
    pr_proof.py ci                               the check `proof` of .github/workflows/proof.yml

proof.json has one entry for each result that the owner asked for:
    {"proof": [{"item": "<the result>", "kind": "run|test|none", "did": "<what you did and saw>", "command": "...",
                "output": "<the real output>", "screenshot": "<path of a picture>", "why": "..."}]}
- run: you used the real feature. A page changed -> give a `screenshot`, or say in `why` why there is none.
- test: only a test shows it. Say in `why` what stopped a real use.
- none: it is not proven. Say in `why` why not.
Put text.md and the pictures in one folder. Then: gh pr create --body-file <text.md> --attach <picture>

The text of a PR is data: this script only reads it, and no part of it goes in a shell command.
It cannot see a false proof, a result that nobody named, or a proof that is older than the newest commit.
"""

import json
import os
import re
import sys
from pathlib import Path

import pr_body
from automerge import TEXT
from page_files import changes_page
from shell import Stop, run, stop

AGENT_TEXT = re.compile(r"^(skills|rules)/|(^|/)(CLAUDE|AGENTS)\.md$")  # text that an agent follows. A change of it changes what the agent does
README = re.compile(r"(^|/)README\.md$")
TESTS = re.compile(r"\b(pytest|unittest|vitest|jest|(npm|pnpm|yarn) (run )?test)\b")
OWN_PATH = re.compile(r"[/-]Users[/-]\w")
NO_REASON = re.compile(r"(the reviewer gave no \w+\.?)?$")


def needs_proof(files):
    """The changed files that are more than documentation."""
    return [f for f in files if not TEXT.search(f) or (AGENT_TEXT.search(f) and not README.search(f))]


def section(text):
    """(the lines before the first result, the results) of the Proof section, or None. Text in an HTML comment does not count: GitHub hides it."""
    intro, results, inside, found, hidden = [], [], False, False, False
    for line, kind in pr_body.marked(text):
        if hidden or (kind == "text" and line.lstrip().startswith("<!--")):
            hidden = "-->" not in line
        elif kind == "text" and line.strip() == "## Proof" and not found:
            inside = found = True
        elif kind == "text" and inside and pr_body.ends_proof(line):
            inside = False
        elif inside and kind == "text" and re.match(r"###(\s|$)", line):
            results.append({"item": line.lstrip("#").strip(), "text": [], "code": []})
        elif inside and kind != "fence":
            (results[-1][kind] if results else intro).append(line)
    return (intro, results) if found else None


def reason(lines, start):
    """The reason after `start`: None when no line has it, "" when the line gives no reason."""
    line = next((x for x in lines if x.startswith(start)), None)
    if line is None:
        return None
    text = line.removeprefix(start).strip()
    return "" if NO_REASON.match(text) else text


def result_problems(r):
    """What is missing in one result that says it is proven."""
    out, code = [], [x for x in r["code"] if x.strip()]
    only_test = reason(r["text"], "Only a test:")
    if only_test == "":
        out.append("say after `Only a test:` why no real use was possible")
    if not [x for x in r["text"] if x.strip() and not x.startswith(("Only a test:", "No picture:", "![", "Screenshot not uploaded."))]:
        out.append("say what you did and what you saw")
    if not code or not code[0].startswith("$ "):
        out.append("give the command in a code block, on a line that starts with `$ `")
    elif all(x.startswith("$ ") for x in code):
        out.append("give the real output under the command")
    if only_test is None and any(x.startswith("$ ") and TESTS.search(x) for x in code):
        out.append("the command runs tests. Use the real feature, or write `Only a test: <why no real use was possible>`")
    return out


def look(text, files, page, live=True):
    """(what is missing, the results that are not proven, how many are proven). page: a person can see the change on a page. live: the text is on GitHub."""
    missing, open_, proven = [], [], 0
    changed, found = needs_proof(files), section(text)
    if pr_body.SECRET.search(text):
        missing.append("The text has a token or a key. Remove it, and make that key invalid.")
    if OWN_PATH.search(text):
        missing.append("The text has a private path of a Mac (`/Users` and a name). Write `~`.")
    if found is None:
        return [*missing, "The text has no section `## Proof`." + ("" if changed else f" Add it with this line: {pr_body.ONLY_DOCS}")], open_, proven
    intro, results = found
    says_docs = any(x.strip() == pr_body.ONLY_DOCS for x in intro)
    if not changed and not results:
        return missing + ([] if says_docs else [f"The section `## Proof` does not say: {pr_body.ONLY_DOCS}"]), open_, proven
    if says_docs:
        missing.append(f"The proof says that only documentation changed, but these files need proof: {', '.join(changed[:5])}")
    elif not results:
        missing.append("The section `## Proof` has no result. Add one part `### <result>` for each result that the owner asked for.")
    for r in results:
        why = reason(r["text"], "Not proven:")
        if why is None:
            wrong = result_problems(r)
            proven += not wrong
            missing += [f"{r['item'] or 'A result with no name'}: {x}" for x in wrong]
        elif why:
            open_.append(f"{r['item']}: {why}")
        else:
            missing.append(f"{r['item']}: say after `Not proven:` why not")
    if changed and results and len(open_) == len(results):
        missing.append("No result is proven. Prove at least one, with a real use or a test.")
    shown = [x for r in results for x in r["text"]]
    pictures = [x for x in shown if re.search(r"!\[.*?\]\(|<img ", x)]
    if page and results and not pictures and not reason(shown, "No picture:"):
        missing.append("The change is on a page that a person can see. Add a picture, or a line `No picture: <why>`.")
    if live and any(re.search(r"!\[.*?\]\((?!https?://)", x) for x in pictures):
        missing.append("A picture is only a path, so nobody can see it. Upload it with `gh pr edit --attach`.")
    return missing, open_, proven


def json_problems(proof):
    """What the text of the PR cannot show: an output that is empty after a command of more than one line."""
    return [f"{p.get('item')}: `output` is empty" for p in proof if p.get("kind") in ("run", "test") and not str(p.get("output") or "").strip()]


def base_branch():
    """Where the branch started, as `start_point` of home/work_folder.py finds it. With no GitHub: the commit of the main folder."""
    head = run("git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD", check=False)
    main_folder = run("git", "worktree", "list", "--porcelain").split("\n")[1].removeprefix("HEAD ")
    other = main_folder if main_folder != run("git", "rev-parse", "HEAD") else ""  # the same commit: this is the main folder, or no new commit
    names = (head, "origin/main", "origin/master", other, "main", "master")
    return next((b for b in names if b and run("git", "rev-parse", "--verify", "-q", b, check=False)), None) or stop("found no main branch to compare with")


def main(words):
    ci = words == ["ci"]
    if not (ci or (len(words) == 2 and words[0] == "check") or (len(words) in (2, 3) and words[0] == "write")):
        print(__doc__)  # before each git command: the form shows in each folder
        return 2
    base = "HEAD^1" if ci else base_branch()  # in CI, HEAD is the merge of the PR into its base
    files = [f for f in run("git", "diff", "--no-renames", "--name-only", "-z", f"{base}...HEAD").split("\0") if f]
    extra, live = [], True
    if ci:
        text = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())["pull_request"]["body"] or ""
    elif words[0] == "check":
        text = json.loads(run("gh", "pr", "view", words[1], "--json", "body"))["body"]
    else:
        path, live = Path(words[1]), False
        data = json.loads(Path(words[2]).read_text()) if len(words) == 3 else {}
        extra = json_problems(data.get("proof") or [])
        new = pr_body.proof(data, len(words) == 3)
        text = pr_body.clean(pr_body.replace_proof(path.read_text(), new)).replace(str(Path.home()), "~")
        path.write_text(text)
    missing, open_, proven = look(text, files, changes_page(Path.cwd(), files), live)
    missing += extra
    # In CI each line that holds text of the PR starts with our own command, so GitHub runs no command from that text.
    for start, lines in (("::error title=Proof::" if ci else "MISSING: ", missing), ("::warning title=Not proven::" if ci else "NOT PROVEN: ", open_)):
        for x in lines:
            print(start + re.sub(r"[\r\n]", " ", x))
    if missing:
        print("The proof is not complete. How to write it: skills/shipit/pr_proof.py")
    else:
        print(f"The proof is complete: {proven} proven, {len(open_)} not proven." if needs_proof(files) else "Only documentation changed: no proof is needed.")
    return 1 if missing else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Stop as e:
        sys.exit(f"The check could not run: {e}")
