"""Runner for /irs:quick. Run it from the repo's main folder: python3 quick.py docs/quick/<slug>.md

It builds one tool on branch `quick-<slug>` with fresh headless `claude -p` sessions:
build (shipit implementer rules + build.md) -> check round 1 (shipit reviewer rules + check.md) -> (findings: fix -> check round 2)
-> architecture page (page.md). Then it pushes and opens one PR.
The PR merges by itself only when the spec says `automerge: yes`, the last check is clean (no stop list item
beyond the spec's approved list), CI passes and the architecture page is complete.
Run files go to .git/quick/<slug>/run-<n>/ (never committed). It prints one JSON summary.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHIPIT = HERE.parent / "shipit"
sys.path.insert(0, str(SHIPIT))
from checks import line, wait_checks

CI_TIMEOUT = 1200  # seconds to wait for the PR's CI checks
BUILD_MODEL, CHECK_MODEL, PAGE_MODEL = "sonnet", "opus", "sonnet"
BUDGET_USD = {"build": 10, "fix": 5, "check": 5, "page": 5}  # cap per session; a runaway session stops at it
# Lean start for each headless session (docs/token-management.md, "quick sessions"): no MCP servers, no skills,
# only the tools a build needs. Not --bare: it needs an API key and ignores the claude.ai login.
LEAN = ["--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--disable-slash-commands",
        "--tools", "Read,Edit,Write,Bash,Grep,Glob"]
# 5-minute cache: no subagents, so model calls are seconds apart. Short Bash output keeps test logs small.
LEAN_ENV = {"FORCE_PROMPT_CACHING_5M": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "BASH_MAX_OUTPUT_LENGTH": "10000"}
PAGE_KIT = HERE.parent / "architecture" / "page"  # the full flow's page instructions and templates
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


def claude(prompt, rules, log, model, budget):
    """One fresh headless session with `rules` in its system prompt. Save its JSON log; return (cost stats, its last reply)."""
    r = subprocess.run(
        ["claude", "-p", prompt, "--model", model, "--permission-mode", "auto", "--output-format", "json",
         "--append-system-prompt-file", str(rules), "--max-budget-usd", str(budget), *LEAN],
        check=False, capture_output=True, text=True, env={**os.environ, **LEAN_ENV},
    )
    log.write_text(r.stdout or r.stderr)
    try:
        reply = json.loads(r.stdout)
    except json.JSONDecodeError:
        return {"usd": 0, "error": (r.stderr or r.stdout)[-300:]}, ""
    stats = {"usd": round(reply.get("total_cost_usd") or 0, 2), "minutes": round((reply.get("duration_ms") or 0) / 60000, 1),
             "calls": reply.get("num_turns")}
    if reply.get("subtype") == "error_max_budget_usd":
        stats["stopped"] = f"budget cap ${budget} reached"
    return stats, str(reply.get("result", ""))


def read(path, reply, key):
    """The session's output file; else the last JSON object with `key` in its reply (a session can fail to write the file)."""
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        pass
    for i in range(len(reply) - 1, -1, -1):
        if reply[i] == "{":
            try:
                obj = json.JSONDecoder().raw_decode(reply[i:])[0]
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and key in obj:
                return obj
    return None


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
    spec_abs = Path(top) / spec
    approved = R / "spec.md"  # the owner's copy: the check reads the stop list from it, never from the branch
    approved.write_text(text)
    sessions = {}
    # Each session gets shipit's subagent rules first, then the quick file that maps and overrides them.
    rules = {}
    for name, agent_file in (("build", "implementer.md"), ("check", "reviewer.md")):
        rules[name] = R / f"rules-{name}.md"
        rules[name].write_text((SHIPIT / agent_file).read_text() + "\n\n" + (HERE / f"{name}.md").read_text())

    def build(mode, k, findings=None):
        out = R / f"{mode}-{k}.json"
        extra = f", findings file {findings}" if findings else ""
        prompt = f"Follow the quick build rules in your system prompt. Inputs: spec {spec_abs}, mode {mode}{extra}, output {out}."
        sessions[f"{mode}-{k}"], reply = claude(prompt, rules["build"], R / f"{mode}-{k}.log.json", BUILD_MODEL, BUDGET_USD[mode])
        result = read(out, reply, "status") or {}  # no output file: the check looks at the commits
        if result.get("status") == "andon":
            finish({"state": "andon", "branch": branch, "andon": result.get("andon"), "sessions": sessions, "run_dir": str(R)}, result_file)
        if result.get("status") == "failing":
            finish({"state": "failed", "detail": f"the {mode} session could not finish: {result.get('test_output') or result.get('detail') or 'it gave no reason'}", "branch": branch, "sessions": sessions, "run_dir": str(R)}, result_file)
        return out

    def check(k, extra=""):
        out = R / f"check-{k}.json"
        prompt = f"Follow the quick check rules in your system prompt. Inputs: spec {spec_abs}, approved spec {approved}, base {base}, round {k}{extra}, output {out}."
        for name in (f"check-{k}", f"check-{k}-again"):  # a check that gives no result runs one more time
            sessions[name], reply = claude(prompt, rules["check"], R / f"{name}.log.json", CHECK_MODEL, BUDGET_USD["check"])
            if result := read(out, reply, "verdict"):
                out.write_text(json.dumps(result))  # the fix reads this file, and the result can come from the reply
                return result
        return {"verdict": "none"}

    start = run("git", "rev-parse", "HEAD")
    build("build", 1)
    c = check(1)
    if c.get("verdict") == "findings":
        fix_base = run("git", "rev-parse", "HEAD")
        fix = build("fix", 1, R / "check-1.json")
        c = check(2, f", prior findings file {R / 'check-1.json'}, implementer result {fix}, fix_base {fix_base}")

    if run("git", "rev-parse", "HEAD") == start:
        finish({"state": "failed", "detail": "the build made no commit", "sessions": sessions, "run_dir": str(R)}, result_file)

    # The architecture page comes last, so it describes the final code. A failed page blocks the merge.
    page_start = run("git", "rev-parse", "HEAD")
    out = R / "page.json"
    prompt = (f"Follow the quick page rules in your system prompt. Inputs: spec {spec_abs}, page instructions {PAGE_KIT / 'instructions.md'}, "
              f"templates {PAGE_KIT / 'templates'}, output {out}.")
    sessions["page"], reply = claude(prompt, HERE / "page.md", R / "page.log.json", PAGE_MODEL, BUDGET_USD["page"])
    p = read(out, reply, "status") or {"status": "failing", "detail": "the page session wrote no output file"}
    page_files = run("git", "diff", "--name-only", page_start, "HEAD").splitlines()
    page_outside = [f for f in page_files if not PAGE_PATHS.match(f)]
    if not page_files:
        page_ok, page = False, f"not written: {p.get('detail', 'the page session made no commit')}"
    elif p.get("status") != "done":
        page_ok, page = False, f"docs/architecture/index.html (incomplete: {p.get('detail', 'no detail')})"
    else:
        page_ok, page = True, "docs/architecture/index.html"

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
            f"automerge: {'yes' if automerge else 'no'}\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n"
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
    state = "PR waits for you" if reason else "merged"
    if not reason:
        run("git", "checkout", "-q", "main", check=False)
        run("git", "pull", "-q", "--ff-only", check=False)
    finish({
        "state": state, "reason": reason, "pr": pr, "checks": checks_line, "verdict": verdict,
        "findings": c.get("findings", []), "risk": c.get("risk", []), "e2e": c.get("e2e"), "page": page,
        "sessions": sessions, "total_usd": round(sum(s.get("usd", 0) for s in sessions.values()), 2), "run_dir": str(R),
    }, result_file)


if __name__ == "__main__":
    main()
