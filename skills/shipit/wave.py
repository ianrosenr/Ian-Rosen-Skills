"""Wave runner for /irs:shipit wave mode. Run it from the app repo's main folder: python3 wave.py

A wave is the unchecked items of ready chunks whose `after:` items are all checked on main.
Each item gets its own git worktree and two fresh `claude -p` sessions: /irs:implementme, then /irs:shipit.
An item builds when its own IMPLEMENTME.md is ready. It does not wait for the other items.
An item whose `touch` files overlap an item that builds or has an open PR waits until that PR is merged.
The script looks at GitHub every POLL seconds. After each merge by the owner, it starts each item that can now start.
At most LIMIT items run or wait for a merge at the same time.
It ends when no session runs and no PR of the wave is open. It never merges. Then it prints one JSON summary.
Progress: `.git/shipit/wave.log`. To stop it: create the file `.git/shipit/wave-stop`. It then starts no new session.
An item marked `(repo: <name>)` builds in the clone `../<name>` next to this repo, with its issue and PR there.
Once that PR merges, it counts as done, and the next PRs here check it in plan.md.
The script never changes the files in the main folder after its start, so the owner can plan the next chunk there.
/irs:ready opens a plan PR for each chunk (branch `plan-chunk-N`). The items of the chunk start when the owner merged it.
"""

import atexit
import json
import os
import re
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path

from checks import line, wait_checks
from roles import PLUGINS, claude_args, session_env, update_plugin

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
CHUNK = re.compile(r"^### Chunk (\d+): .*?\| status: (\w+)(.*)$")
ITEM = re.compile(r"^- \[([ xX])\] (T-\d+): (.*)$")
AFTER = re.compile(r"\(after: ([^)]*)\)")
REPO = re.compile(r"\(repo: ([^)]*)\)")
TOUCH = re.compile(r"^- touch: ((?:`[^`]+`(?:, | and )?)+)", re.M)
PLAN_BRANCH = "plan-chunk-"
NOT_COMPARED = {"plan.md", "IMPLEMENTME.md"}
# 5-minute prompt cache for implementme: its calls are seconds apart, and a 5-minute cache write costs
# 1.25x input against 2x for the 1-hour default. Not for shipit: it can wait longer than 5 minutes on a subagent.
# The setting is not in the Claude Code docs. See docs/token-management.md.
IMPLEMENTME_ENV = {"FORCE_PROMPT_CACHING_5M": "1"}
# Seconds to wait for a PR's CI checks before the wave reports it.
CI_TIMEOUT = 1200
# Seconds that one git or gh command can take.
RUN_TIMEOUT = 120
# Seconds between two looks at GitHub for a merged PR.
POLL = 30
LIMIT = 4  # items at the same time: each one that runs, and each PR that waits for the owner
# The states, next to each PR, that wait for the owner.
FOR_OWNER = {"needs you", "approve plan", "not clean", "no PR", "failed", "plan PR", "no plan PR", "paused"}
# Saves a report for the daily review. A computer without this script keeps only the local file.
ADD_REPORT = Path.home() / "Projects" / "shipit-reports" / "add-report.sh"
PIDS = None  # the file with the process ids of this wave (one_wave)


def parse_plan(text):
    """Chunks with their items. An item with no `after:` mark depends on the item above it in plan.md."""
    chunks, current, last = [], None, None
    for line in text.splitlines():
        if m := CHUNK.match(line):
            repo = re.search(r"\| repo: (\S+)", m.group(3))
            current = {"n": int(m.group(1)), "status": m.group(2), "repo": repo and repo.group(1), "items": [], "full": False}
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
                "line": line,
                "done": m.group(1) != " ",
                "deps": deps,
                "owner": "owner task" in m.group(3).split(": ", 1)[0].lower(),  # in the short name only
                "repo": repo.group(1) if repo else current["repo"],
            })
            current["full"] = current["full"] or " | done: " in m.group(3)  # /irs:ready cuts it when it shortens a done chunk
            last = m.group(2)
    return chunks


def find_wave(chunks, merged=frozenset()):
    """Return (wave ids, notes for items you must do, finished chunks, tick ids).

    finished: chunks with every item checked that still need a chunk report: `status: ready`, or `status: done`
    with full item lines. shipit sets `done` in the PR that checks the last item; /irs:ready shortens a done chunk later.

    merged: unchecked items whose PR in another repo is merged. They count as done, and the wave's PRs check them.
    """
    items = [i for c in chunks for i in c["items"]]
    done, known = {i["id"] for i in items if i["done"]} | set(merged), {i["id"] for i in items}
    wave, notes, finished, tick = [], [], [], []
    for c in chunks:
        if c["items"] and all(i["done"] for i in c["items"]) and (c["status"] == "ready" or (c["status"] == "done" and c["full"])):
            finished.append(c["n"])
        if c["status"] != "ready":
            continue
        for i in c["items"]:
            if i["id"] in merged and not i["done"]:
                tick.append(i["id"])
                continue
            unknown = [d for d in i["deps"] if d not in known]
            if i["done"] or (not unknown and any(d not in done for d in i["deps"])):
                continue
            if unknown:
                notes.append({"item": i["id"], "state": "blocked", "detail": f"after: {', '.join(unknown)} is not in plan.md"})
            elif i["owner"]:
                notes.append({"item": i["id"], "state": "owner task", "detail": "do it, then check it in plan.md"})
            else:
                wave.append(i["id"])
    return wave, notes, finished, tick


def plan_landed(main_plan, n):
    """True when main's plan.md shows chunk n as ready or done. A squash merge breaks `git branch --merged`."""
    return any(c["n"] == n and c["status"] in ("ready", "done") for c in parse_plan(main_plan))


def compared(files):
    """The files that count in an overlap check. A README does not count: a conflict there is text, quick to fix.
    A file in a `migrations` folder also counts as the folder: two items that each add number 004 give a wrong chain."""
    names = {f for f in files if f not in NOT_COMPARED and Path(f).name != "README.md"}
    return names | {f.split("migrations/")[0] + "migrations/" for f in names if "migrations" in Path(f).parts[:-1]}


def touch_files(implementme):
    """The files that two items must not both change at the same time."""
    return compared(f for line in TOUCH.findall(implementme) for f in re.findall(r"`([^`]+)`", line))  # a line can name several files


def questions(implementme):
    """The text of the Questions section."""
    part = implementme.split("## Questions", 1)
    return part[1].split("\n## ", 1)[0].strip() if len(part) == 2 else "(no Questions section)"


def questions_none(implementme):
    return questions(implementme) in ("- none", "none")


def plan_stale(wt, base, implementme):
    """True when `base` changed a file that this IMPLEMENTME.md names, after the planning session read it."""
    if subprocess.run(["git", "merge-base", "--is-ancestor", "HEAD", base], cwd=wt).returncode:
        return False  # the branch has commits of an earlier build: shipit build step 2 handles that
    changed = compared(run("git", "diff", "--name-only", "HEAD", base, cwd=wt).splitlines())
    files = implementme.split("\n## Files", 1)[-1].split("\n## ", 1)[0]
    return bool(compared(f.split(":")[0] for f in re.findall(r"`([^`]+)`", files)) & changed)  # reuse lines say `path:function`


def run(*cmd, cwd=None, check=True):
    """The output of a short command. A command that hangs (for example git behind a Keychain window) must not stop the loop."""
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=RUN_TIMEOUT)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)  # its child processes too: git starts several
        except OSError:
            pass  # it ended at this moment
        p.communicate()
        out, err = "", f"no answer after {RUN_TIMEOUT} s. Look for a window that asks for a password"
    if check and p.returncode:
        stop(f"{' '.join(cmd)} failed: {err.strip()[-300:]}")
    return out.strip()


class Stop(Exception):
    pass


def stop(message):
    raise Stop(message)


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


def claude(wt, role, prompt, out, env=None, add_dir=None):
    """One fresh headless session with the context of its role (roles.py). Save its JSON; return (ok, last part of its reply, session stats)."""
    r = subprocess.Popen(
        ["claude", "-p", prompt, "--plugin-dir", str(PLUGIN_ROOT), "--permission-mode", "auto", "--output-format", "json", *claude_args(role)]
        + (["--add-dir", str(add_dir)] if add_dir else []),
        cwd=wt, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**session_env(role), **(env or {})},
    )
    if PIDS:  # a session lives on when this script is killed, so the next wave must see it
        with PIDS.open("a") as f:
            f.write(f" {r.pid}")
    r.stdout, r.stderr = r.communicate()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(r.stdout or r.stderr)
    try:
        reply = json.loads(r.stdout)
        return r.returncode == 0 and not reply.get("is_error"), str(reply.get("result", ""))[-400:], session_stats(reply)
    except json.JSONDecodeError:
        return False, (r.stderr or r.stdout)[-400:], {}


def plugin_commit():
    """The plugin cache folder has the commit as its name. A clone of the skills repo does not."""
    return PLUGIN_ROOT.name if re.fullmatch(r"[0-9a-f]{7,40}", PLUGIN_ROOT.name) else None


def fact(report, name):
    m = re.search(rf"^\| {name} \| (.*?) \|$", report, re.M)
    return m.group(1) if m else ""


def lost_build(wt, base):
    """True when the worktree has commits or changes to tracked files of a build. A new start would delete them."""
    commits = run("git", "log", "--format=%s", f"{base}..HEAD", cwd=wt, check=False).splitlines()
    changes = run("git", "status", "--porcelain", "--untracked-files=no", cwd=wt, check=False)
    return bool(changes or commits)


def stopped_next(tid, result, wt):
    """What the owner does with an item that has a report and no PR."""
    if result.startswith("clean"):
        return f"the review was clean, but there is no PR: ask Claude in {wt} to push the branch and open the PR"
    if result.startswith("andon"):
        return f"answer the question in the report: /irs:implementme {tid} in {wt}, then /clear and /irs:shipit there"
    return (f"its branch stays in {wt}. To finish it: ask Claude there to fix the open findings of the report and to open the PR. "
            f"To build it from zero: git worktree remove --force {wt}, then /irs:shipit. Optional: /irs:retro {tid}")

def failure_report(repo, tid, plan_line, problem, reply, pr, stats, run_dir):
    """Text of the report for a session that ended without its own report. Same headings as report-template.md."""
    reply = "\n".join(f"    {text}" for text in (reply.strip() or "(empty)").splitlines())
    cost = ", ".join(f"{k} {v}" for k, v in stats.items()) or "not known: the session gave no valid JSON"
    title = plan_line.split(f"{tid}: ", 1)[-1].split(": ", 1)[0].split(" | ", 1)[0]
    number = pr and pr.rstrip("/").split("/")[-1]
    return f"""# Shipit report: {repo} {tid} {title}

wave.py wrote this report, because the session wrote none.

## Facts
| fact | value |
|---|---|
| repo | {repo} |
| item | {tid}: {title.replace("|", "/")} |
| item type | not known |
| mode | build (wave) |
| date | {time.strftime("%Y-%m-%d")} |
| result | not clean ({problem}) |
| PR | {f"#{number}" if pr else "no PR"} |
| CI checks | {"not checked" if pr else "no PR"} |
| plugin commit | {plugin_commit() or "not recorded"} |
| skill versions | not known |
| agent types | not known |
| learn mode | not known |

## Task
{plan_line}

## Outcome
- Review rounds: not known.
- Andons: not known.
- Owner steps: not known.
- Failure: {problem}.

## Steps
1. The session ended: {problem}. The last part of its output:

{reply}

## Change size
not known

## Review findings
none: not known, because the session wrote no report.

## Deviations from the skill
- {problem}. Cause: not known. Read the session's output above.

## Cost
Session: {cost}.

## Time
- Run: {stats.get("minutes", "not known")} min.

## Skill changes suggested
none: wave.py does not look for the cause.

## Next
Run dir: {run_dir}
"""


def save_failure_report(text, run_dir, name, add_report=None):
    """Write the report and give it to add-report.sh. Return where it is. A failed save never stops the wave.
    The name is not report.md: the next wave skips an item that has a report.md."""
    add_report = add_report or ADD_REPORT  # read here, not in the signature: a test can then replace it
    path = run_dir / "wave-failure.md"
    path.write_text(text)
    if not add_report.exists():
        return f"failure report: {path}"
    try:
        for _ in range(2):  # add-report.sh refuses a bad format once, then saves it with a note. Some facts are not known here.
            r = subprocess.run([str(add_report), str(path), name], capture_output=True, text=True, timeout=120)
            if r.returncode == 0:
                break
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"failure report: {path} (not saved in {add_report.parent}: {e})"
    if r.returncode:
        return f"failure report: {path} (not saved in {add_report.parent}: {r.stderr.strip()[-200:]})"
    warning = f" ({r.stderr.strip()[-200:]})" if "not pushed" in r.stderr else ""
    return f"failure report: {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else path}{warning}"


def has_report(run_dir, start):
    """True when this run wrote report.md. An older file is from an earlier run."""
    path = run_dir / "report.md"
    return path.exists() and path.stat().st_mtime >= start


def remove(wt, top):
    branch = run("git", "branch", "--show-current", cwd=wt, check=False)
    run("git", "worktree", "remove", "--force", str(wt), cwd=top, check=False)
    if branch:
        run("git", "branch", "-D", branch, cwd=top, check=False)


def common_dir(path):
    return (path / run("git", "rev-parse", "--git-common-dir", cwd=path)).resolve()


def one_wave(common, how):
    """Stop when another wave of this repo, or one of its sessions, still runs: a second wave removes its worktrees
    and starts each session a second time. The file has the process id of the wave, then of each session."""
    global PIDS
    path = common / "shipit" / "wave.pid"
    for pid in path.read_text().split() if path.exists() else []:
        try:
            os.kill(int(pid), 0)  # no signal: it only tests that the process is there
        except (OSError, ValueError):
            continue
        if not re.search(r"wave\.py|claude", run("ps", "-p", pid, "-o", "command=", check=False)):
            continue  # the system gave this number to another program
        stop(f"A wave already runs in this repo (process {pid}). Wait until it ends, then run again. {how}")
    path.parent.mkdir(exist_ok=True)
    path.write_text(str(os.getpid()))
    atexit.register(path.unlink, missing_ok=True)
    PIDS = path


def notify(text):
    """Show a notification on the owner's Mac. The Claude session hears nothing until the wave ends."""
    if sys.platform == "darwin":
        subprocess.run(["osascript", "-e", "on run a", "-e", 'display notification (item 1 of a) with title "shipit"', "-e", "end run", text], capture_output=True)


def use_newest_skills():
    """Update the plugin and start its wave.py instead of this one. An open session keeps its old skills, also after /clear."""
    if not PLUGIN_ROOT.is_relative_to(PLUGINS / "cache"):
        return  # a clone of the skills repo: the developer chose this version
    newest = update_plugin()
    if newest and newest.resolve() != PLUGIN_ROOT:
        script = str(newest / "skills" / "shipit" / "wave.py")
        os.execv(sys.executable, [sys.executable, script, *sys.argv[1:]])


def main():
    top = Path(run("git", "rev-parse", "--show-toplevel"))
    common = (top / run("git", "rev-parse", "--git-common-dir", cwd=top)).resolve()
    if (top / run("git", "rev-parse", "--git-dir", cwd=top)).resolve() != common:
        stop("This is a worktree. Run /irs:shipit in the repo's main folder.")
    log, stop_file = common / "shipit" / "wave.log", common / "shipit" / "wave-stop"
    one_wave(common, f"Progress: tail -f {log}. To stop it: touch {stop_file}")
    stop_file.unlink(missing_ok=True)
    worktrees = top.parent / f"{top.name}-worktrees"
    this_full = run("gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner", cwd=top)
    this_repo = this_full.split("/")[-1]
    # An item built in another repo: its PR body says this line (shipit build step 7). Several apps can share
    # that repo and reuse T-numbers, so the line, not the branch name, tells that the PR is for this plan.
    marker = f"plan.md is in {this_full}."

    pool = ThreadPoolExecutor(max_workers=32)
    jobs = {}  # item -> its session that runs now: kind ("plan" or "build"), future, folders
    ended = {}  # item -> the summary line of an item that this run does not start again
    sessions = {}  # item -> {"implementme": stats, "shipit": stats}
    planned_here, had_pr, said = set(), set(), {}

    def say(tid, state, detail):
        """Add a line to the progress file when the state of an item changes."""
        if said.get(tid) != (state, detail):
            said[tid] = (state, detail)
            with log.open("a") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {tid}: {state}: {detail}\n")
            if state.startswith("PR") or state in FOR_OWNER:
                notify(f"{tid}: {state}")

    def build_item(wt, root, prompt, out):
        """Runs in a thread: the build session, then the wait for the CI checks of its PR."""
        start = time.time()
        result = claude(wt, "wave-shipit", prompt, out)
        branch = run("git", "branch", "--show-current", cwd=wt, check=False) if wt.exists() else ""
        # No current branch (a rebase that stopped) -> no PR: `gh pr list --head ""` gives the PRs of all branches.
        pr = branch and run("gh", "pr", "list", "--head", branch, "--json", "number,url", "-q", ".[0].url", cwd=root, check=False)
        return result, start, pr, wait_checks(pr, cwd=root, timeout=CI_TIMEOUT) if pr else None

    def end_job(tid, job):
        """Write the summary line of a session that ended."""
        wt, root, run_dir = job["wt"], job["root"], job["run_dir"]

        def save_failure(problem, result, pr=None):
            text = failure_report(job["repo"], tid, job["line"], problem, result[1], pr, result[2], run_dir)
            return save_failure_report(text, run_dir, f"{time.strftime('%Y-%m-%d')}-{job['repo']}-{tid}")

        if job["kind"] == "plan":
            result = job["future"].result()
            sessions.setdefault(tid, {})["implementme"] = result[2]
            if not (wt / "IMPLEMENTME.md").exists():
                saved = save_failure("implementme wrote no IMPLEMENTME.md", result)
                ended[tid] = {"item": tid, "state": "failed", "detail": f"implementme wrote no IMPLEMENTME.md: {result[1]} ({saved})"}
                remove(wt, root)
            return
        result, start, pr, checks = job["future"].result()
        sessions.setdefault(tid, {})["shipit"] = result[2]
        report = f"report: {run_dir / 'report.md'}"
        if not has_report(run_dir, start):
            report = save_failure("shipit wrote no report.md", result, pr)
        if pr:
            state, failed = checks
            if state == "pass":
                ended[tid] = {"item": tid, "state": "PR", "detail": pr}
            elif state == "none":
                ended[tid] = {"item": tid, "state": "PR, no CI", "detail": f"{pr}: {line(state, failed, CI_TIMEOUT)}"}
            else:
                ended[tid] = {"item": tid, "state": "PR, CI failed" if state == "failed" else "PR, CI not done", "detail": f"{pr}: {line(state, failed, CI_TIMEOUT)}"}
            run("git", "worktree", "remove", "--force", str(wt), cwd=root, check=False)
        else:
            ended[tid] = {"item": tid, "state": "no PR", "detail": f"{result[1]} ({report}; folder: {wt})"}

    def look(again):
        """Read main, plan.md and the PRs. Start each session that can start now. Return the data of the summary."""
        # Read the PRs before main. A PR that merges between the two then shows as open, and its files stay held for one more look.
        open_prs = json.loads(run("gh", "pr", "list", "--state", "open", "--limit", "100", "--json", "number,headRefName,files", cwd=top))
        run("git", "fetch", "-q", "--prune", "origin", cwd=top)
        if not again and run("git", "branch", "--show-current", cwd=top) == "main":
            run("git", "merge", "-q", "--ff-only", "origin/main", cwd=top, check=False)  # only at the start. Changes of the owner -> main stays
        for ref in run("git", "for-each-ref", "--format=%(refname:short) %(upstream:track)", "refs/heads", cwd=top).splitlines() if not again else []:
            if ref.endswith(" [gone]"):
                run("git", "branch", "-D", ref.split()[0], cwd=top, check=False)  # fails for a branch in a worktree: kept

        main_plan = run("git", "show", "origin/main:plan.md", cwd=top)
        plan_prs = []  # the open plan PRs: the wave waits for them
        plan_notes = []
        local = run("git", "for-each-ref", "--format=%(refname:short)", f"refs/heads/{PLAN_BRANCH}*", cwd=top).splitlines()
        on_github = [p["headRefName"] for p in open_prs if p["headRefName"].startswith(PLAN_BRANCH)]
        for branch in sorted({*local, *on_github}):
            n = branch[len(PLAN_BRANCH):]
            if not n.isdigit():
                continue  # not a branch of /irs:ready (for example plan-chunk-3-backup)
            pr = next((p for p in open_prs if p["headRefName"] == branch), None)
            if plan_landed(main_plan, int(n)):
                run("git", "branch", "-D", branch, cwd=top, check=False)
            elif pr:
                plan_prs.append(branch)
                plan_notes.append({"item": f"chunk {n}", "state": "plan PR", "detail": f"#{pr['number']}: review and merge it; then the items of the chunk start"})
            else:
                plan_notes.append({"item": f"chunk {n}", "state": "no plan PR", "detail": f"git push -u origin {branch} && gh pr create --head {branch} --fill; then merge it"})

        chunks = parse_plan(main_plan)
        items = {i["id"]: i for c in chunks for i in c["items"]}
        elsewhere = {}  # item -> name of the other repo it is built in
        for tid, i in items.items():
            name = i["repo"] and i["repo"].split("/")[-1]
            if name and name != this_repo:
                elsewhere[tid] = name
        clones = {n: top.parent / n for n in set(elsewhere.values()) if (top.parent / n / ".git").exists()}
        other_prs = {}  # item built elsewhere -> its PRs in that repo
        for tid, name in elsewhere.items():
            if not items[tid]["done"] and name in clones:
                prs = json.loads(run("gh", "pr", "list", "--state", "all", "--search", f"{tid} in:title", "--json", "state,title,body,url,files", cwd=clones[name]))
                other_prs[tid] = [p for p in prs if p["title"].startswith(f"{tid}:") and marker in (p["body"] or "")]
        for clone in clones.values():  # never checkout or pull there: its main folder can have the owner's changes
            run("git", "fetch", "-q", "--prune", "origin", cwd=clone)
        merged = {t for t, prs in other_prs.items() if any(p["state"] == "MERGED" for p in prs)}
        wave, summary, finished, tick = find_wave(chunks, merged)
        summary += plan_notes
        plan_top = worktrees / "plan"  # the sessions of other repos read plan.md and the ADRs of origin/main here
        if any(t in elsewhere for t in wave):
            if plan_top.exists():
                run("git", "checkout", "-q", "--detach", "origin/main", cwd=plan_top)
            else:
                run("git", "worktree", "add", "-q", "--detach", str(plan_top), "origin/main", cwd=top)
        approve_plans = (common / "irs-approve-plans").exists() or (common / "irs-review").is_file()  # irs-review: the old name. A folder is from an old hook

        root, commons, base, wt = {}, {}, {}, {}  # per item: repo main folder, git common dir, start ref, worktree
        for tid in wave:
            name = elsewhere.get(tid)
            if name and name not in clones:
                owner_repo = items[tid]["repo"] if "/" in items[tid]["repo"] else f"{this_full.split('/')[0]}/{name}"
                summary.append({"item": tid, "state": "no clone", "detail": f"gh repo clone {owner_repo} {top.parent / name}; then /irs:shipit again"})
                continue
            root[tid] = clones[name] if name else top
            commons[tid] = common_dir(root[tid]) if name else common
            base[tid] = "origin/main"
            wt[tid] = root[tid].parent / f"{root[tid].name}-worktrees" / (f"{this_repo}-{tid}" if name else tid)
        shipit = lambda tid: commons[tid] / "shipit" / tid  # noqa: E731

        def plan_arg(t):
            # The other repo has no plan.md of this project (homelab has its own PLAN.md), so give the path.
            return f" plan={plan_top / 'plan.md'}" if t in elsewhere else ""

        def start(tid, kind, function, *args, **more):
            job = {"kind": kind, "wt": wt[tid], "root": root[tid], "run_dir": shipit(tid), "repo": elsewhere.get(tid, this_repo), "line": items[tid]["line"], **more}
            jobs[tid] = {**job, "future": pool.submit(function, *args)}
            say(tid, "started", "planning (/irs:implementme)" if kind == "plan" else "build (/irs:shipit)")

        for tid, e in ended.items():
            if e["state"].startswith("PR") and (tid in merged or items.get(tid, {}).get("done")):
                e["state"] = "merged"
        # An item that builds now or has an open PR -> the files that it changes. No other item can change them now.
        busy = {t: j["files"] for t, j in jobs.items() if j["kind"] == "build"}
        new, planned = [], []
        for tid in wt:
            if tid in elsewhere:
                pr = next((p for p in other_prs.get(tid, []) if p["state"] == "OPEN"), None)
            else:
                pr = next((p for p in open_prs if p["headRefName"].startswith(f"t-{tid[2:]}-")), None)
            if tid in jobs:
                continue
            if pr:
                busy[tid] = {(root[tid], f) for f in compared(f["path"] for f in pr["files"])}
                if not ended.get(tid, {}).get("state", "").startswith("PR"):  # not built by this run
                    ended.pop(tid, None)
                    summary.append({"item": tid, "state": "PR open", "detail": f"{pr['url'] if tid in elsewhere else '#' + str(pr['number'])}: review and merge it"})
                    run("git", "worktree", "remove", str(wt[tid]), cwd=root[tid], check=False)  # no --force: git keeps a folder with changes that are not committed
                had_pr.add(tid)
            elif tid in had_pr:
                ended[tid] = {"item": tid, "state": "PR closed", "detail": "its PR was closed without a merge. The next start of /irs:shipit builds it again"}
            elif tid in ended:
                continue
            elif wt[tid].exists() and (shipit(tid) / "report.md").exists():
                report = shipit(tid) / "report.md"
                result = fact(report.read_text(), "result")
                summary.append({"item": tid, "state": "not clean", "detail": f"{stopped_next(tid, result, wt[tid])} (report: {report})"})
            elif (wt[tid] / "IMPLEMENTME.md").exists():
                planned.append(tid)
            elif wt[tid].exists() and lost_build(wt[tid], base[tid]):  # the build ended after it removed IMPLEMENTME.md (build step 7)
                summary.append({"item": tid, "state": "not clean", "detail": f"{wt[tid]} has work of a build, but no report.md, no IMPLEMENTME.md and no PR: "
                                f"ask Claude there to finish it and open the PR. To build it from zero: git worktree remove --force {wt[tid]}"})
            else:
                new.append(tid)

        stopping = stop_file.exists()
        # An item takes a place from its first session until its PR is merged or closed.
        full = lambda: len(jobs) + len(busy.keys() - jobs.keys()) >= LIMIT  # noqa: E731
        no_place = f"{LIMIT} items already run or wait for your merge; it starts when a place is free"
        for tid in planned:
            text = (wt[tid] / "IMPLEMENTME.md").read_text()
            files = {(root[tid], f) for f in touch_files(text)}
            other = next((o for o in busy if busy[o] & files), None)
            if not questions_none(text):  # keep the draft: the owner answers its questions in the worktree, and the next look builds it
                summary.append({"item": tid, "state": "needs you", "detail": f"answer the questions: run /irs:implementme {tid}{plan_arg(tid)} in {wt[tid]}; then /irs:shipit in {top}. Found under Questions: {' '.join(questions(text).split())[:300]}"})
            elif approve_plans and tid in planned_here:
                summary.append({"item": tid, "state": "approve plan", "detail": f"read {wt[tid] / 'IMPLEMENTME.md'} (edits: /irs:implementme {tid}{plan_arg(tid)} in that folder), then run /irs:shipit again"})
            elif other:
                summary.append({"item": tid, "state": "held", "detail": f"edits the same files as {other}; it starts when the PR of {other} is merged"})
            elif stopping:
                continue
            elif full():
                summary.append({"item": tid, "state": "waiting", "detail": no_place})
            elif plan_stale(wt[tid], base[tid], text):
                new.append(tid)  # main changed a file that the plan names, so plan it again
            else:
                run("git", "merge", "-q", "--ff-only", base[tid], cwd=wt[tid], check=False)
                # A PR in this repo also checks each item that merged in another repo: the same line in each PR, so no conflict.
                ticks = f" tick {','.join(tick)}" if tick and tid not in elsewhere else ""
                start(tid, "build", build_item, wt[tid], root[tid], f"/irs:shipit wave-item{ticks}", shipit(tid) / "wave-shipit.json", files=files)
                busy[tid] = files
        for tid in new if not stopping else []:
            if full():
                summary.append({"item": tid, "state": "waiting", "detail": no_place})
                continue
            if wt[tid].exists():
                remove(wt[tid], root[tid])
            else:  # the owner deleted the folder: git still lists the worktree, and its empty branch is still there
                run("git", "worktree", "prune", cwd=root[tid], check=False)
                for branch in run("git", "for-each-ref", "--format=%(refname:short)", f"refs/heads/t-{tid[2:]}-*", cwd=root[tid]).splitlines():
                    run("git", "branch", "-d", branch, cwd=root[tid], check=False)  # -d keeps a branch that has commits
            # Another plan can have a live item with this number in the same repo: then its record stays.
            others = [p for p in wt[tid].parent.glob(f"*{tid}") if p != wt[tid]]
            if (shipit(tid) / "report.md").exists() and not others:  # of an earlier build, or of an item with this number in the plan of another repo
                shipit(tid).rename(shipit(tid).with_name(f"{tid}.old-{time.strftime('%Y%m%d-%H%M%S')}"))
            run("git", "worktree", "add", "-q", "--detach", str(wt[tid]), base[tid], cwd=root[tid])
            planned_here.add(tid)
            add_dir = plan_top if tid in elsewhere else None  # the headless session can then read plan.md and the ADRs there
            start(tid, "plan", claude, wt[tid], "wave-implementme", f"/irs:implementme {tid} wave{plan_arg(tid)}", shipit(tid) / "wave-implementme.json", IMPLEMENTME_ENV, add_dir)

        summary += ended.values()
        carried = any(e["state"].startswith(("PR", "merged")) and t not in elsewhere for t, e in ended.items())  # a PR in this repo checks the tick items
        for tid in tick:
            detail = "the PRs of this run check it in plan.md" if carried else "no PR of this run checks it in plan.md: the next PR of an item here does, or check it by hand"
            summary.append({"item": tid, "state": f"merged in {elsewhere[tid]}", "detail": detail})
        order = {t: i for i, t in enumerate(wave)}
        summary.sort(key=lambda s: order.get(s["item"], -1))
        for s in summary:
            say(s["item"], s["state"], s["detail"])
        return {"approve_plans": approve_plans, "chunk_reports_needed": [n for n in finished if not (common / "shipit" / f"chunk-{n}.md").exists()], "items": summary}, bool(busy or plan_prs)

    out = None
    while True:
        for tid in [t for t in jobs if jobs[t]["future"].done()]:
            end_job(tid, jobs.pop(tid))
        try:
            out, open_work = look(out is not None)
        except Stop as e:
            if out is None:
                raise
            say("wave", "paused", str(e))  # the next look tries again
            open_work = True
        else:
            said.pop("wave", None)
        if not jobs and (not open_work or stop_file.exists()):
            break
        if jobs:
            wait([j["future"] for j in jobs.values()], timeout=POLL, return_when="FIRST_COMPLETED")
        else:
            time.sleep(POLL)
    for s in out["items"]:
        if s["item"] in sessions:
            s["sessions"] = sessions[s["item"]]
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    use_newest_skills()
    try:
        main()
    except Stop as e:
        print(json.dumps({"stop": str(e)}))
        sys.exit(1)
