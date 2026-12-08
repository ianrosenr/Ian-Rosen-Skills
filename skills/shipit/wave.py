"""Wave runner for /irs:shipit wave mode. Run it from the app repo's main folder: python3 wave.py

A wave is the unchecked items of ready chunks whose `after:` items are all checked on main.
Each item gets its own git worktree and two fresh `claude -p` sessions: /irs:implementme, then /irs:shipit.
Items whose `touch` files overlap an earlier item wait for the next wave. The script prints one JSON summary.
"""

import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from checks import line, wait_checks

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
CHUNK = re.compile(r"^### Chunk (\d+): .*?\| status: (\w+)(.*)$")
ITEM = re.compile(r"^- \[([ x])\] (T-\d+): (.*)$")
AFTER = re.compile(r"\(after: ([^)]*)\)")
REPO = re.compile(r"\(repo: ([^)]*)\)")
TOUCH = re.compile(r"^- touch: `([^`]+)`", re.M)
NOT_COMPARED = {"plan.md", "IMPLEMENTME.md"}
# 5-minute prompt cache for implementme: its calls are seconds apart, and a 5-minute cache write costs
# 1.25x input against 2x for the 1-hour default. Not for shipit: it can wait longer than 5 minutes on a subagent.
# The setting is not in the Claude Code docs. See docs/token-management.md.
IMPLEMENTME_ENV = {"FORCE_PROMPT_CACHING_5M": "1"}
# Seconds to wait for a PR's CI checks before the wave reports it.
CI_TIMEOUT = 1200


def parse_plan(text):
    """Chunks with their items. An item with no `after:` mark depends on the item above it in plan.md."""
    chunks, current, last = [], None, None
    for line in text.splitlines():
        if m := CHUNK.match(line):
            repo = re.search(r"\| repo: (\S+)", m.group(3))
            current = {"n": int(m.group(1)), "status": m.group(2), "repo": repo and repo.group(1), "items": []}
            chunks.append(current)
        elif line.startswith("#"):
            current = None  # another heading (for example `### Later`) ends the chunk
        elif (m := ITEM.match(line)) and current:
            after, repo = AFTER.search(m.group(3)), REPO.search(m.group(3))
            if after:
                deps = [] if after.group(1).strip() == "none" else [d.strip() for d in after.group(1).split(",")]
            else:
                deps = [last] if last else []
            current["items"].append({
                "id": m.group(2),
                "done": m.group(1) == "x",
                "deps": deps,
                "owner": "owner task" in m.group(3).split(": ", 1)[0].lower(),  # in the short name only
                "repo": repo.group(1) if repo else current["repo"],
            })
            last = m.group(2)
    return chunks


def find_wave(chunks, this_repo):
    """Return (wave ids, notes for items you or another repo must do, ready chunks with every item checked)."""
    items = [i for c in chunks for i in c["items"]]
    done, known = {i["id"] for i in items if i["done"]}, {i["id"] for i in items}
    wave, notes, finished = [], [], []
    for c in chunks:
        if c["status"] != "ready":
            continue
        if all(i["done"] for i in c["items"]):
            finished.append(c["n"])
        for i in c["items"]:
            unknown = [d for d in i["deps"] if d not in known]
            if i["done"] or (not unknown and any(d not in done for d in i["deps"])):
                continue
            if unknown:
                notes.append({"item": i["id"], "state": "blocked", "detail": f"after: {', '.join(unknown)} is not in plan.md"})
            elif i["owner"]:
                notes.append({"item": i["id"], "state": "owner task", "detail": "do it, then check it in plan.md"})
            elif i["repo"] and i["repo"].split("/")[-1] != this_repo:
                notes.append({"item": i["id"], "state": "other repo", "detail": f"build it in {i['repo']}"})
            else:
                wave.append(i["id"])
    return wave, notes, finished


def touch_files(implementme):
    return set(TOUCH.findall(implementme)) - NOT_COMPARED


def questions_none(implementme):
    part = implementme.split("## Questions", 1)
    return len(part) == 2 and part[1].split("\n## ", 1)[0].strip() == "- none"


def hold_overlaps(planned):
    """planned: [(id, touch set)] in plan order. Return {held id: earlier id it overlaps}."""
    taken, held = {}, {}
    for tid, files in planned:
        hit = next((taken[f] for f in files if f in taken), None)
        if hit:
            held[tid] = hit
        else:
            taken.update({f: tid for f in files})
    return held


def run(*cmd, cwd=None, check=True):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and r.returncode:
        stop(f"{' '.join(cmd)} failed: {r.stderr.strip()[-300:]}")
    return r.stdout.strip()


def stop(message):
    print(json.dumps({"stop": message}))
    sys.exit(1)


def session_stats(reply):
    """Cost, calls, minutes and cache lifetime of one headless session, from its JSON output."""
    cache = (reply.get("usage") or {}).get("cache_creation") or {}
    m5, h1 = cache.get("ephemeral_5m_input_tokens", 0), cache.get("ephemeral_1h_input_tokens", 0)
    return {
        "usd": round(reply.get("total_cost_usd") or 0, 2),
        "calls": reply.get("num_turns"),
        "minutes": round((reply.get("duration_ms") or 0) / 60000, 1),
        "cache": "5m" if m5 and not h1 else "1h" if h1 and not m5 else "mixed" if m5 else "none",
    }


def claude(wt, prompt, out, env=None):
    """One fresh headless session. Save its JSON; return (ok, last part of its reply, session stats)."""
    r = subprocess.run(
        ["claude", "-p", prompt, "--plugin-dir", str(PLUGIN_ROOT), "--permission-mode", "auto", "--output-format", "json"],
        cwd=wt, capture_output=True, text=True, env={**os.environ, **(env or {})},
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(r.stdout or r.stderr)
    try:
        reply = json.loads(r.stdout)
        return r.returncode == 0 and not reply.get("is_error"), str(reply.get("result", ""))[-400:], session_stats(reply)
    except json.JSONDecodeError:
        return False, (r.stderr or r.stdout)[-400:], {}


def remove(wt, top):
    branch = run("git", "branch", "--show-current", cwd=wt, check=False)
    run("git", "worktree", "remove", "--force", str(wt), cwd=top, check=False)
    if branch:
        run("git", "branch", "-D", branch, cwd=top, check=False)


def main():
    top = Path(run("git", "rev-parse", "--show-toplevel"))
    common = (top / run("git", "rev-parse", "--git-common-dir", cwd=top)).resolve()
    if (top / run("git", "rev-parse", "--git-dir", cwd=top)).resolve() != common:
        stop("This is a worktree. Run /irs:shipit in the repo's main folder.")
    if run("git", "status", "--porcelain", "--untracked-files=no", cwd=top):  # untracked files stay out of the worktrees
        stop("The working tree has changes to tracked files. Commit or stash them, then run again.")
    run("git", "checkout", "main", cwd=top)
    run("git", "pull", "--ff-only", cwd=top)
    run("git", "fetch", "--prune", cwd=top)
    for ref in run("git", "for-each-ref", "--format=%(refname:short) %(upstream:track)", "refs/heads", cwd=top).splitlines():
        if ref.endswith(" [gone]"):
            run("git", "branch", "-D", ref.split()[0], cwd=top, check=False)  # fails for a branch in a worktree: kept

    this_repo = run("gh", "repo", "view", "--json", "name", "-q", ".name", cwd=top)
    wave, summary, finished = find_wave(parse_plan((top / "plan.md").read_text()), this_repo)
    open_prs = json.loads(run("gh", "pr", "list", "--state", "open", "--json", "number,headRefName", cwd=top))
    review_on = (common / "irs-review").exists()
    wt_root = top.parent / f"{top.name}-worktrees"
    wt = {tid: wt_root / tid for tid in wave}
    shipit = lambda tid: common / "shipit" / tid  # noqa: E731

    new, planned = [], []
    for tid in wave:
        pr = next((p["number"] for p in open_prs if p["headRefName"].startswith(f"t-{tid[2:]}-")), None)
        if pr:
            summary.append({"item": tid, "state": "PR open", "detail": f"#{pr}: review and merge it"})
        elif wt[tid].exists() and (shipit(tid) / "report.md").exists():
            summary.append({"item": tid, "state": "not clean", "detail": f"/irs:retro {tid}, then /irs:shipit in {wt[tid]}"})
        elif (wt[tid] / "IMPLEMENTME.md").exists():
            run("git", "merge", "-q", "--ff-only", "main", cwd=wt[tid], check=False)
            planned.append(tid)
        else:
            if wt[tid].exists():
                remove(wt[tid], top)
            run("git", "worktree", "add", "-q", "--detach", str(wt[tid]), "main", cwd=top)
            new.append(tid)

    sessions = {}  # item -> {"implementme": stats, "shipit": stats}
    with ThreadPoolExecutor(max_workers=max(len(new), 1)) as pool:
        results = dict(zip(new, pool.map(lambda t: claude(wt[t], f"/irs:implementme {t} wave", shipit(t) / "wave-implementme.json", IMPLEMENTME_ENV), new)))
    for tid in new:
        sessions.setdefault(tid, {})["implementme"] = results[tid][2]
        if not (wt[tid] / "IMPLEMENTME.md").exists():
            summary.append({"item": tid, "state": "failed", "detail": f"implementme wrote no IMPLEMENTME.md: {results[tid][1]}"})
            remove(wt[tid], top)

    ready = []
    for tid in [t for t in wave if t in planned or t in new]:
        path = wt[tid] / "IMPLEMENTME.md"
        if not path.exists():
            continue
        if questions_none(path.read_text()):
            ready.append(tid)
        else:  # keep the draft: the owner answers its questions in the worktree, and the next wave builds it
            summary.append({"item": tid, "state": "needs you", "detail": f"answer the questions: run /irs:implementme {tid} in {wt[tid]}; then /irs:shipit in the main folder"})
    held = hold_overlaps([(t, touch_files((wt[t] / "IMPLEMENTME.md").read_text())) for t in ready])
    for tid, other in held.items():
        summary.append({"item": tid, "state": "held", "detail": f"edits the same files as {other}; next wave"})
        remove(wt[tid], top)
    ready = [t for t in ready if t not in held]

    build = [t for t in ready if not (review_on and t in new)]
    for tid in ready:
        if tid not in build:
            summary.append({"item": tid, "state": "review", "detail": f"read {wt[tid] / 'IMPLEMENTME.md'}, then run /irs:shipit again"})

    with ThreadPoolExecutor(max_workers=max(len(build), 1)) as pool:
        results = dict(zip(build, pool.map(lambda t: claude(wt[t], "/irs:shipit wave-item", shipit(t) / "wave-shipit.json"), build)))
    for tid in build:
        sessions.setdefault(tid, {})["shipit"] = results[tid][2]
        branch = run("git", "branch", "--show-current", cwd=wt[tid], check=False)
        pr = run("gh", "pr", "list", "--head", branch, "--json", "number,url", "-q", ".[0].url", cwd=top, check=False)
        if pr:
            state, failed = wait_checks(pr, cwd=top, timeout=CI_TIMEOUT)
            if state == "pass":
                summary.append({"item": tid, "state": "PR", "detail": pr})
            else:
                summary.append({"item": tid, "state": "PR, CI failed" if state == "failed" else "PR, CI not done", "detail": f"{pr}: {line(state, failed, CI_TIMEOUT)}"})
            run("git", "worktree", "remove", "--force", str(wt[tid]), cwd=top, check=False)
        else:
            summary.append({"item": tid, "state": "no PR", "detail": f"{results[tid][1]} (report: {shipit(tid) / 'report.md'}; folder: {wt[tid]})"})

    order = {t: i for i, t in enumerate(wave)}
    summary.sort(key=lambda s: order.get(s["item"], -1))
    for s in summary:
        if s["item"] in sessions:
            s["sessions"] = sessions[s["item"]]
    print(json.dumps({"review_on": review_on, "chunk_reports_needed": [n for n in finished if not (common / "shipit" / f"chunk-{n}.md").exists()], "items": summary}, indent=1))


if __name__ == "__main__":
    main()
