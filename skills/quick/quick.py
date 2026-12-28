"""Runner for /irs:quick. Run it from the repo's main folder: python3 quick.py docs/quick/<slug>.md

It builds one tool on branch `quick-<slug>` with fresh headless `claude -p` sessions:
build -> check round 1 -> (findings: fix -> check round 2) -> architecture page. Then it pushes and opens one PR.
rules/contracts.json has the tools, the model and the limits of each one (modes quick-build, quick-check, quick-fix, quick-check-2, quick-page).
The PR merges by itself only when the spec says `automerge: yes`, the last check is clean (no stop list item
beyond the spec's approved list), CI passes and the architecture page is complete.
Run files go to .git/quick/<slug>/run-<n>/ (never committed). It prints one JSON summary.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "shipit"))
from agent_input import block, message, project_rules
from agents import Agents
from automerge import critical
from checks import line, wait_checks
from run_record import FAILED, End, State

CI_TIMEOUT = 1200  # seconds to wait for the PR's CI checks
TEMPLATES = HERE.parent / "architecture" / "page" / "templates"
# the only files the page session may change; a change elsewhere blocks the merge (nothing checks this commit)
PAGE_PATHS = re.compile(r"^(docs/architecture/.*|docs/README\.md|AGENTS\.md)$")
HEADER = r"^slug: ([a-z0-9-]+) \| automerge: (yes|no)"


def run(*cmd, check=True):
    r = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if check and r.returncode:
        finish({"state": "failed", "detail": f"{' '.join(cmd)} failed: {r.stderr.strip()[-300:]}"})
    return r.stdout.strip()


def finish(result, out=None):
    if out:
        out.write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    sys.exit(0)


def locked(text):
    """The parts of the spec only the owner can change: the header line and the Security and cost section."""
    header = re.search(HEADER, text, re.MULTILINE)
    section = text.split("## Security and cost", 1)[-1].split("\n## ", 1)[0]
    return (header and header.group(0)), section.strip()


def main():
    spec = Path(sys.argv[1])
    text = spec.read_text()
    header = re.search(HEADER, text, re.MULTILINE)
    if not header:
        finish({"state": "failed", "detail": f"{spec}: no `slug: <slug> | automerge: yes|no` line"})
    if run("git", "ls-files", "plan.md"):  # git compares the exact name: PLAN.md is another file, also on a Mac
        finish({"state": "failed", "detail": "this repo has a plan.md, so it uses the full flow. Start `irs grill <feature>`."})
    slug, automerge = header.group(1), header.group(2) == "yes"
    title = text.splitlines()[0].lstrip("# ").strip()
    branch = f"quick-{slug}"
    common = Path(run("git", "rev-parse", "--path-format=absolute", "--git-common-dir"))
    top = run("git", "rev-parse", "--show-toplevel")
    root = common / "quick" / slug
    root.mkdir(parents=True, exist_ok=True)
    n = len(list(root.glob("run-*"))) + 1
    R = root / f"run-{n}"
    R.mkdir()
    result_file = root / "result.json"

    if run("git", "branch", "--show-current") != branch:  # new build; a resume starts on the branch
        if run("git", "branch", "--list", branch):
            finish({"state": "failed", "detail": f"branch {branch} exists. Run /irs:quick to resume, or delete the branch."})
        if run("git", "status", "--porcelain", "--untracked-files=no"):
            finish({"state": "failed", "detail": "tracked files have changes. Commit or stash them, then run again."})
        run("git", "checkout", "-q", "main")
        run("git", "pull", "-q", "--ff-only")
        run("git", "checkout", "-q", "-b", branch)
        run("git", "add", str(spec))
        run("git", "commit", "-q", "-m", f"quick: {slug}: spec")
    base = run("git", "merge-base", "main", "HEAD")
    state = State(R / "state.json")
    agents = Agents(Path(top), R, state, lambda: False, lambda text: print(text, file=sys.stderr, flush=True))

    def stop(state_name, detail, **more):
        finish({"state": state_name, "detail": detail, "branch": branch, "sessions": state["sessions"], "run_dir": str(R), **more}, result_file)

    def agent(mode, label, *blocks, **values):
        """One session. Its first message has the project rules and the spec whole."""
        return agents.run(mode, label, lambda out: message(*project_rules(Path(top)), block("spec", spec.read_text()), *blocks, spec=spec, **values, out=out))

    def build(mode, label, *blocks):
        result = agent(mode, label, *blocks)
        if result["status"] == "andon":
            stop("andon", "", andon=result.get("andon"))
        if result["status"] == "failing":
            stop("failed", f"{label} could not finish: {result.get('test_output') or result.get('detail') or 'it gave no reason'}")
        if left := run("git", "status", "--porcelain", "--untracked-files=no"):
            stop("failed", f"{label} left changes that are not committed: {left}")
        if locked(spec.read_text()) != locked(text):  # the check trusts this part of the spec, so look before it
            stop("failed", f"{label} changed the spec's automerge line or Security and cost section")
        return result

    def check(mode, label, *blocks, **values):
        try:
            return agent(mode, label, *blocks, base=base, **values)
        except End as e:
            if e.state != FAILED:
                raise
            return {"verdict": "none"}  # no result after two requests

    start = run("git", "rev-parse", "HEAD")
    try:
        done = [build("quick-build", "build-1")]
        if run("git", "rev-parse", "HEAD") == start:
            stop("failed", "the build made no commit")
        c = check("quick-check", "check-1")
        if c["verdict"] == "findings":
            fix_base, findings = run("git", "rev-parse", "HEAD"), block("findings", json.dumps(c["findings"], indent=1))
            fix = build("quick-fix", "fix-1", findings)
            done.append(fix)
            told = {key: fix[key] for key in ("fixed", "disputed", "notes") if fix.get(key)}
            c = check("quick-check-2", "check-2", findings, block("fix result", json.dumps(told, indent=1)), fix_base=fix_base)

        # The architecture page comes last, so it describes the final code. A failed page blocks the merge.
        page_start = run("git", "rev-parse", "HEAD")
        try:
            p = agent("quick-page", "page", templates=TEMPLATES)
        except End as e:
            p = {"status": "failing", "detail": e.reason}
    except End as e:
        stop("failed", str(e.reason))
    done += [c, p]
    page_files = run("git", "diff", "--name-only", page_start, "HEAD").splitlines()
    page_outside = [f for f in page_files if not PAGE_PATHS.match(f)]
    if not page_files:
        page_ok, page = False, f"not written: {p.get('detail', 'the page session made no commit')}"
    elif p.get("status") != "done":
        page_ok, page = False, f"docs/architecture/index.html (incomplete: {p.get('detail', 'no detail')})"
    else:
        page_ok, page = True, "docs/architecture/index.html"
    decisions = [str(x) for d in done for x in d.get("decisions_added") or []]
    notes = [(str(n.get("text")) if isinstance(n, dict) else str(n), isinstance(n, dict) and bool(n.get("security"))) for d in done for n in d.get("notes") or []]

    verdict = c.get("verdict")
    run("git", "push", "-q", "-u", "origin", branch)
    pr = run("gh", "pr", "list", "--head", branch, "--json", "url", "-q", ".[0].url")
    if not pr:
        goal = text.split("## Goal", 1)[-1].split("\n## ", 1)[0].strip()
        findings = "\n".join(f"- {f.get('id')}: {f.get('problem')}" for f in c.get("findings", [])) or "- none"
        risk = "\n".join(f"- {r.get('item')}: {r.get('where')}: {r.get('detail')}" for r in c.get("risk", [])) or "- none"
        body = (
            f"{goal}\n\nSpec: `{spec}`\n\n## Check\n- verdict: {verdict}\n- end-to-end: {c.get('e2e', 'not run')}\n"
            f"- tests: {c.get('test_output', 'not run')}\n- architecture page: {page}\n\n## Open findings\n{findings}\n\n## Stop list hits\n{risk}\n\n"
            + "".join(f"## {name}\n{chr(10).join(f'- {x}' for x in rows)}\n\n" for name, rows in (("Decisions of the build", decisions), ("Notes", [n for n, security in notes if not security])) if rows)
            + f"automerge: {'yes' if automerge else 'no'}\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n"
        )
        (R / "pr-body.md").write_text(body)
        pr = run("gh", "pr", "create", "--title", f"quick: {title}", "--body-file", str(R / "pr-body.md")).splitlines()[-1]

    ci_state, failed = wait_checks(pr, cwd=top, timeout=CI_TIMEOUT)
    checks_line = line(ci_state, failed, CI_TIMEOUT)
    reason = None
    if locked(spec.read_text()) != locked(text):
        reason = "the build changed the spec's automerge line or Security and cost section"
    elif page_outside:
        reason = f"the page session changed files outside the page files: {', '.join(page_outside)}"
    elif kinds := critical(dict.fromkeys(run("git", "diff", "--name-only", base, "HEAD").splitlines(), 0), "", "").keys() & {"deploy or CI", "secret or login"}:
        reason = f"it changes files of this kind: {', '.join(sorted(kinds))}"
    elif not automerge:
        reason = "the owner asked to read the PR (automerge: no)"
    elif verdict == "risk":
        reason = "the check found a security or cost item the spec does not approve"
    elif verdict == "none":
        reason = "the check session gave no result two times, so nobody checked the last change"
    elif verdict != "clean":
        reason = "the check is not clean after round 2"
    elif ci_state not in ("pass", "none"):
        reason = checks_line
    elif not page_ok:
        reason = f"the architecture page is not complete: {page}"
    if not reason:
        for method in ("--squash", "--merge", "--rebase"):  # the repo can turn off some merge methods
            r = subprocess.run(["gh", "pr", "merge", pr, method, "--delete-branch"], check=False, capture_output=True, text=True)
            if r.returncode == 0:
                break
        else:
            reason = f"merge failed: {r.stderr.strip()[-200:]}"
    ended = "PR waits for you" if reason else "merged"
    if not reason:
        run("git", "checkout", "-q", "main", check=False)
        run("git", "pull", "-q", "--ff-only", check=False)
    finish({
        "state": ended, "reason": reason, "pr": pr, "checks": checks_line, "verdict": verdict,
        "findings": c.get("findings", []), "risk": c.get("risk", []), "e2e": c.get("e2e"), "page": page,
        "decisions_added": decisions, "notes": [n for n, _ in notes],
        "sessions": state["sessions"], "total_usd": round(sum(s.get("usd", 0) for s in state["sessions"]), 2), "run_dir": str(R),
    }, result_file)


if __name__ == "__main__":
    main()
