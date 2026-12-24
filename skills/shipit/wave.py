"""Wave runner for /irs:shipit wave mode. Run it from the app repo's main folder: python3 wave.py

A wave is the unchecked items of ready chunks whose `after:` items are all checked on main.
Each item gets its own git worktree and two fresh `claude -p` sessions: /irs:implementme, then /irs:shipit.
An item builds when its own IMPLEMENTME.md is ready. It does not wait for the other items.
An item whose `touch` files overlap an item that builds or has an open PR waits until that PR is merged.
The script looks at GitHub every POLL seconds. After each merge by shipit, it starts each item that can now start.
At most LIMIT items run or wait for a merge at the same time.
An item whose only open `after:` item has a PR is planned ahead, on the code of that PR. It builds after the merge, from main.
After each merge it puts the newest main into each other open PR of an item (update_branch).
It ends when no session runs and only the owner can move the work: each PR waits for the owner, or for nothing.
It waits for GitHub (checks, an update, a merge) at most WAIT_LIMIT seconds with no session. Then it prints one JSON summary.
After the owner merges, the next /irs:shipit starts the items that can start then.
Only one wave runs for one GitHub repo (one_wave), also from a second clone.
It merges a PR when automerge.py finds no reason for the owner. The file `.git/irs-owner-merges` turns that off: then it only writes what it would merge.
Progress: `.git/shipit/wave.log`. To stop it: create the file `.git/shipit/wave-stop`. It then starts no new session.
An item marked `(repo: <name>)` builds in the clone `../<name>` next to this repo, with its issue and PR there.
Once that PR merges, it counts as done, and the next PRs here check it in plan.md.
The script never changes the files in the main folder after its start, so the owner can plan the next chunk there.
/irs:ready opens and merges a plan PR for each chunk (branch `plan-chunk-N`). The items of the chunk start after that merge.
A plan PR that is still open merges here when plan_pr.py allows it. Else it waits for the owner.
Each other open PR of only plan text (not an item PR, not a draft) merges the same way.
"""

import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import suppress
from pathlib import Path

import automerge
import plan_pr
from checks import line, wait_checks
from roles import PLUGINS, claude_args, session_env, update_plugin

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
CHUNK = re.compile(r"^### Chunk (\d+): .*?\| status: (\w+)(.*)$")
ITEM = re.compile(r"^- \[([ xX])\] (T-\d+): (.*)$")
AFTER = re.compile(r"\(after: ([^)]*)\)")
REPO = re.compile(r"\(repo: ([^)]*)\)")
# A touch line, also one that a planning session wrote in another form (`- **Touch:** ...`). Group 1: the text after it.
TOUCH = re.compile(r"(?im)^\s*[-*]\s+\**touch\b\**\s*:?\**(.*)$")
PATHS = re.compile(r"\s*((?:\**`[^`]+`\**(?:, | and )?)+)")  # the file names at the start of that text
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
# Seconds that one session can take. The longest real one took about 25 minutes. Without a limit, one that hangs keeps the run open forever.
SESSION_TIMEOUT = 2 * 60 * 60
# Seconds between two looks at GitHub.
POLL = 30
# Seconds that the run waits for GitHub (checks, an update with main, a merge) when no session runs. Then it reports.
WAIT_LIMIT = CI_TIMEOUT
LIMIT = 4  # items at the same time: each one that runs, and each PR that waits for the owner
# Saves a report for the daily review. A computer without this script keeps only the local file.
ADD_REPORT = Path.home() / "Projects" / "shipit-reports" / "add-report.sh"
LOCK = None  # the open lock file of this wave (one_wave). Each session gets it too, so a session that outlives this script holds the lock
RECORD = {}  # what the lock file says: the wave, its folder, its start and its sessions
RECORD_LOCK = threading.Lock()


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
    circle = {i["id"]: set(i["deps"]) & known for i in items if i["id"] not in done}  # what stays can never start
    while free := {t for t, deps in circle.items() if not deps & circle.keys()}:
        circle = {t: deps for t, deps in circle.items() if t not in free}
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
            if i["id"] in circle:
                notes.append({"item": i["id"], "state": "blocked", "detail": f"it can never start: its `after:` items wait for each other ({', '.join(sorted(circle))}). Correct plan.md"})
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


def find_ahead(chunks, wave, done, with_pr):
    """{item: the item that it needs} for each item that can be planned now and not built: all its `after:` items are
    done, except one item of this wave that has an open PR in this repo."""
    ahead = {}
    for i in (i for c in chunks if c["status"] == "ready" for i in c["items"]):
        need = [d for d in i["deps"] if d not in done]
        if not i["done"] and not i["owner"] and len(need) == 1 and need[0] in wave and need[0] in with_pr:
            ahead[i["id"]] = need[0]
    return ahead


def plan_checks(before, after):
    """The items that a PR checks in plan.md, or None when it also changes something else there."""
    ids = {i["id"] for c in parse_plan(after) for i in c["items"] if i["done"]} - {i["id"] for c in parse_plan(before) for i in c["items"] if i["done"]}
    return ids if after.strip() in (check_items(before, ids).strip(), check_items(before, ids, close=False).strip()) else None


def check_items(text, ids, close=True):
    """plan.md with these items checked. A ready chunk with each item checked gets `status: done` (shipit build step 7)."""
    for tid in ids:
        text = re.sub(rf"(?m)^- \[ \] {tid}:", f"- [x] {tid}:", text)
    for c in parse_plan(text) if close else []:
        if c["status"] == "ready" and c["items"] and all(i["done"] for i in c["items"]):
            text = re.sub(rf"(?m)^(### Chunk {c['n']}: .*?\| status: )ready\b", r"\1done", text)
    return text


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
    named = (PATHS.match(rest) for rest in TOUCH.findall(implementme))
    return compared(f for m in named if m for f in re.findall(r"`([^`]+)`", m.group(1)))  # a line can name several files


def bad_touch(implementme):
    """What is wrong with the touch lines, or None. A plan with no readable file is never "no files": two items could then change the same file."""
    lines = [m for m in TOUCH.finditer(implementme)]
    if not lines:
        return "it has no line `- touch: `<path>``"
    for m in lines:
        named = PATHS.match(m.group(1))
        # `src/a.py`, src/b.py -> the second name has no backticks, so it would be lost
        if not named or re.match(r"(\S*/\S|\S+\.\w)", m.group(1)[named.end():].lstrip(", ")):
            return f"this line does not have each path in backticks: {m.group(0).strip()[:150]}"
    return None


def questions(implementme):
    """The text of the Questions section."""
    part = implementme.split("## Questions", 1)
    return part[1].split("\n## ", 1)[0].strip() if len(part) == 2 else "(no Questions section)"


def questions_none(implementme):
    return re.fullmatch(r"(- )?none\.?", questions(implementme), re.I) is not None


def earlier_build(wt, base, planned_on):
    """True when the branch has commits of an earlier build. planned_on: the commit that the planning session read.
    It can be the head of the PR of another item, and a squash merge never puts that commit on main."""
    head = run("git", "rev-parse", "HEAD", cwd=wt)
    return head != planned_on and bool(subprocess.run(["git", "merge-base", "--is-ancestor", head, base], cwd=wt).returncode)


def plan_stale(wt, base, implementme, planned_on=""):
    """True when `base` differs from what the planning session read, in a file that this IMPLEMENTME.md names."""
    if earlier_build(wt, base, planned_on):
        return False  # shipit build step 2 handles that
    changed = compared(run("git", "diff", "--no-renames", "--name-only", "HEAD", base, cwd=wt).splitlines())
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


def keep_awake(*how):
    """Stop the idle sleep of the Mac: it pauses each session, so a build of 2 minutes took 22. A closed lid still lets it sleep."""
    if sys.platform == "darwin":
        with suppress(OSError):
            subprocess.Popen(["caffeinate", "-i", "-s", *how], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def claude(wt, role, prompt, out, env=None, add_dir=None):
    """One fresh headless session with the context of its role (roles.py). Save its JSON; return (ok, last part of its reply, session stats)."""
    r = subprocess.Popen(
        ["claude", "-p", prompt, "--plugin-dir", str(PLUGIN_ROOT), "--permission-mode", "auto", "--output-format", "json", *claude_args(role)]
        + (["--add-dir", str(add_dir)] if add_dir else []),
        cwd=wt, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**session_env(role), **(env or {})},
        pass_fds=(LOCK.fileno(),) if LOCK else (),
    )
    if LOCK:
        with RECORD_LOCK:
            RECORD.setdefault("sessions", []).append(r.pid)
            write_record()
    keep_awake("-w", str(r.pid))  # until the session ends
    try:
        stdout, stderr = r.communicate(timeout=SESSION_TIMEOUT)
    except subprocess.TimeoutExpired:
        r.terminate()  # claude then stops its own child processes
        try:
            r.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            r.kill()
        stdout, stderr = "", f"the session did not end after {SESSION_TIMEOUT // 60} minutes, so shipit stopped it"
    keep_awake("-t", "900")  # for the checks, the merge and the next start. Not longer: then only the owner can continue
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(stdout or stderr)
    try:
        reply = json.loads(stdout)
        return r.returncode == 0 and not reply.get("is_error"), str(reply.get("result", ""))[-400:], session_stats(reply)
    except (ValueError, TypeError, AttributeError):  # no JSON, or JSON of another form
        return False, (stderr or stdout)[-400:], {}


def plugin_commit():
    """The plugin cache folder has the commit as its name. A clone of the skills repo does not."""
    return PLUGIN_ROOT.name if re.fullmatch(r"[0-9a-f]{7,40}", PLUGIN_ROOT.name) else None


def fact(report, name):
    m = re.search(rf"^\| {name} \| (.*?) \|$", report, re.M)
    return m.group(1) if m else ""


def move_to(wt, base):
    """Put the branch of a planned item on `base`. Its IMPLEMENTME.md is not in git, so it stays. Return False when git refuses."""
    branch = run("git", "branch", "--show-current", cwd=wt)
    run("git", "checkout", "-q", "--no-track", *(["-B", branch] if branch else ["--detach"]), base, cwd=wt, check=False)
    return run("git", "rev-parse", "HEAD", cwd=wt) == run("git", "rev-parse", base, cwd=wt)


def update_branch(top, folder, branch):
    """Put the newest main into the branch of a PR and push it, never with force. Return None, or what the owner must correct.
    Two PRs that check items on lines near each other always conflict in plan.md, so that conflict is solved here."""
    run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)  # of a run that was killed. Never `prune`: it also drops worktrees of the owner
    run("git", "worktree", "add", "-q", "--detach", str(folder), f"origin/{branch}", cwd=top)
    try:
        try:
            run("git", "merge", "-q", "--no-edit", "-m", f"Merge main into {branch}", "origin/main", cwd=folder)
        except Stop as e:
            files = run("git", "diff", "--name-only", "--diff-filter=U", cwd=folder).splitlines()
            if files != ["plan.md"]:
                return f"conflict with main in {', '.join(files)}" if files else str(e)
            before, ours = (run("git", "show", f"{ref}:plan.md", cwd=folder) for ref in (run("git", "merge-base", "HEAD", "origin/main", cwd=folder), "HEAD"))
            ids = plan_checks(before, ours)
            if ids is None:
                return "conflict with main in plan.md, and the PR changes more there than the check of its item"
            run("git", "checkout", "-q", "--theirs", "plan.md", cwd=folder)  # the plan.md of main
            with (folder / "plan.md").open(newline="") as f:  # keep each line end
                main = f.read()
            with (folder / "plan.md").open("w", newline="") as f:
                f.write(check_items(main, ids))
            run("git", "add", "plan.md", cwd=folder)
            run("git", "commit", "-q", "--no-edit", cwd=folder)
        run("git", "push", "-q", "origin", f"HEAD:refs/heads/{branch}", cwd=folder)
    finally:
        run("git", "worktree", "remove", "--force", str(folder), cwd=top, check=False)


def lost_build(wt, base, planned_on=""):
    """True when the worktree has commits, changes or new files of a build, or git cannot tell. A new start would delete them."""
    try:
        commits = run("git", "log", "--format=%s", f"{base}..HEAD", *([f"^{planned_on}"] if planned_on else []), cwd=wt)
        changes = run("git", "status", "--porcelain", cwd=wt).splitlines()
    except Stop:
        return True
    return bool(commits or [c for c in changes if c != "?? IMPLEMENTME.md"])


def drop_merged(branch, top):
    """Delete a local branch when a merged PR or main has all its commits. Return False when it stays: its commits can be the only copy."""
    heads = run("gh", "pr", "list", "--state", "merged", "--head", branch, "--json", "headRefOid", "-q", ".[].headRefOid", cwd=top, check=False).split()
    if not any(automerge.git(top, "merge-base", "--is-ancestor", f"refs/heads/{branch}", ref) is not None for ref in ["origin/main", *heads]):
        return False
    run("git", "branch", "-D", branch, cwd=top, check=False)  # fails for a branch in a worktree: kept
    return True


def stopped_next(tid, result, wt):
    """What the owner does with an item that has a report and no PR."""
    if result.startswith("clean"):
        return f"the review was clean, but there is no PR: ask Claude in {wt} to push the branch and open the PR"
    if result.startswith("andon"):
        return f"answer the question in the report: /irs:implementme {tid} in {wt}, then /irs:shipit there, in a new session"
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


def lock_path(repo):
    """One lock file for each GitHub repo, so a second clone of the repo sees it too."""
    return Path.home() / ".claude" / "shipit" / "waves" / (repo.lower().replace("/", "--") + ".lock")


def write_record():
    LOCK.seek(0)
    LOCK.truncate()
    LOCK.write(json.dumps(RECORD))
    LOCK.flush()


def one_wave(repo, top, log, stop_file):
    """Stop when another wave of this GitHub repo, or one of its sessions, still runs: a second wave removes its worktrees
    and starts each session a second time. The system frees the lock when the wave and each of its sessions ended."""
    global LOCK
    path = lock_path(repo)
    path.parent.mkdir(parents=True, exist_ok=True)
    f = path.open("a+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.seek(0)
        try:
            other = json.loads(f.read())
        except ValueError:
            other = {}
        f.close()
        stop(refusal(repo, other))
    LOCK = f
    RECORD.clear()
    RECORD.update({"pid": os.getpid(), "folder": str(top), "started": time.strftime("%Y-%m-%d %H:%M %z"), "log": str(log), "stop": str(stop_file)})
    write_record()


def refusal(repo, other):
    """The message for a second wave: what runs, where, since when, and how to stop it."""
    where = f" It started {other.get('started', '(time not known)')} in {other.get('folder', '(folder not known)')}."
    how = f" Progress: tail -f {other['log']}. To stop it: touch {other['stop']}. It then starts no new session, and the sessions that run come to their end." if other.get("log") else ""
    try:
        pid = int(other.get("pid", 0))
        live = pid > 0 and os.kill(pid, 0) is None  # no signal: it only tests that the process is there
    except (OSError, ValueError):
        live = False
    if not other.get("pid"):
        return f"A wave for {repo} starts at this moment. Wait one minute, then run /irs:shipit again to see its state."
    if live:
        return f"A wave already runs for {repo} (process {other['pid']}).{where}{how} Wait until it ends, then run /irs:shipit again."
    sessions = " ".join(str(p) for p in other.get("sessions", []))
    return (f"A wave already runs for {repo}: wave.py ended, but one of its sessions still runs.{where} Session processes: {sessions or 'not known'}. "
            "Wait until they end, or stop them (kill <process>). Then run /irs:shipit again.")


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
    log.parent.mkdir(exist_ok=True)
    this_full = run("gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner", cwd=top)
    one_wave(this_full, top, log, stop_file)
    stop_file.unlink(missing_ok=True)
    worktrees = top.parent / f"{top.name}-worktrees"
    this_repo = this_full.split("/")[-1]
    # An item built in another repo: its PR body says this line (shipit build step 7). Several apps can share
    # that repo and reuse T-numbers, so the line, not the branch name, tells that the PR is for this plan.
    marker = f"plan.md is in {this_full}."

    pool = ThreadPoolExecutor(max_workers=32)
    jobs = {}  # item -> its session that runs now: kind ("plan" or "build"), future, folders
    ended = {}  # item -> the summary line of an item that this run does not start again
    sessions = {}  # item -> {"implementme": stats, "shipit": stats}
    planned_here, had_pr, said = set(), {}, {}  # had_pr: item -> the number or URL of its PR
    conflicts, verdicts, alone, refused = {}, {}, set(), {}  # item -> (its commits, the result); the items that this run merged

    def say(tid, state, detail):
        """Add a line to the progress file when the state of an item changes."""
        if said.get(tid) != (state, detail):
            said[tid] = (state, detail)
            with log.open("a") as f:  # with the offset: the Mac can change its time zone during a run
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S %z')} {tid}: {state}: {detail}\n")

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
            elif not result[0]:
                ended[tid] = {"item": tid, "state": "failed", "detail": f"the planning session ended with an error: {result[1]}. Its plan can be incomplete: read {wt / 'IMPLEMENTME.md'}. "
                              f"The next /irs:shipit builds it. To plan it again first: git worktree remove --force {wt}"}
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

    def care(tid, pr, run_dir, can_check, merged_one):
        """Keep the open PR of an item up to date with main, then decide who merges it. Return (new state or None, note, merged now, waits for GitHub).
        "Waits for GitHub": shipit can still move this PR without the owner (checks, an update, a merge), so the run does not end yet."""
        branch, number = pr["headRefName"], str(pr["number"])
        head, main = (automerge.git(top, "rev-parse", "-q", "--verify", f"origin/{b}") for b in (branch, "main"))
        if not head:
            return None, "", False, False  # merged or deleted since the list was read, or a branch of a fork: nothing for shipit to do
        head, main = head.strip(), main.strip()
        if automerge.git(top, "merge-base", "--is-ancestor", main, head) is None:
            if f"branch refs/heads/{branch}\n" in run("git", "worktree", "list", "--porcelain", cwd=top) + "\n":
                return None, "behind main. A folder on this Mac uses its branch, so shipit does not update it", False, False
            if conflicts.get(tid, ("",))[0] != (head, main):
                try:
                    problem = update_branch(top, worktrees / f"update-{tid}", branch)
                except Stop as e:  # for example no network: the next look tries again, 3 times at most
                    refused[tid] = [x for x in refused.get(tid, []) if x == (head, main)] + [(head, main)]
                    if len(refused[tid]) < 3:
                        return None, f"not updated with main yet: {e}", False, True
                    problem = f"shipit cannot update the branch: {e}"
                if not problem:
                    return None, "updated with main; its checks run again", False, True
                conflicts[tid] = ((head, main), problem)
            return "PR, conflict", f"{conflicts[tid][1]}. Ask Claude to merge main into {branch}, or use the conflict editor of the PR", False, False
        if not automerge.git(top, "ls-tree", "--name-only", "origin/main", ".github/workflows/"):
            return None, "you review it: the repo has no checks", False, False
        live = not (common / "irs-owner-merges").exists()
        key = (head, main, live)
        if verdicts.get(tid, ("",))[0] == key:
            return verdicts[tid][1]
        fields = "number,headRefOid,baseRefName,isDraft,mergeStateStatus,statusCheckRollup,labels,reviews,comments"
        facts = json.loads(run("gh", "pr", "view", number, "--json", fields, cwd=top))
        ci = automerge.ci_state(facts["statusCheckRollup"])
        if facts["headRefOid"] != head or ci == "pending" or facts["mergeStateStatus"] == "UNKNOWN":
            return None, "", False, True  # not known yet: the next look asks again
        before, after = (run("git", "show", f"{ref}:plan.md", cwd=top) for ref in ("origin/main", head))
        checked = plan_checks(before, after)
        report = run_dir / "report.md"
        why = automerge.reasons(top, facts, run_dir, fact(report.read_text(), "result") if report.exists() else "", checked is not None and tid in checked and checked <= can_check)
        if why:
            verdict = ("PR, CI failed" if ci == "failed" else "PR", f"you review it: {'; '.join(why)}", False, False)
            if ci == "pass" and (facts["mergeStateStatus"] != "CLEAN" or facts["labels"]):
                return verdict  # GitHub or the owner can change this with no new commit, so the next look asks again
        elif live and merged_one:
            return None, "shipit merges it after the other merge", False, True  # it needs the newest main first
        else:
            reason = automerge.last_review(run_dir)["owner_review"]["reason"]
            text = f"shipit {'merges' if live else 'would merge'} this PR without your review. All checks of `automerge.py` pass for {head}. The reviewer: {reason}"
            run("git", "fetch", "-q", "origin", cwd=top)
            if run("git", "rev-parse", "origin/main", cwd=top) != main:
                return None, "", False, True  # the owner merged another PR a moment ago: the next look updates this one first
            if not any(head in c.get("body", "") for c in facts["comments"]):
                run("gh", "pr", "comment", number, "--body", f"{automerge.MARK}\n{text}", cwd=top)
            if not live:
                verdict = ("PR", "shipit would merge it without your review (auto-merge is off)", False, False)
            else:
                if (common / "irs-owner-merges").exists():
                    return None, "", False, True  # the owner turned it off a moment ago
                try:
                    run("gh", "pr", "merge", number, "--squash", "--match-head-commit", head, cwd=top)
                except Stop as e:
                    refused[tid] = [x for x in refused.get(tid, []) if x == key] + [key]
                    if len(refused[tid]) < 3:
                        return None, f"not merged yet, shipit tries again: {e}", False, True
                    verdict = (None, f"you review it: {e}", False, False)
                else:
                    alone.add(tid)
                    run("gh", "label", "create", "merged-alone", "--description", "shipit merged this PR without a review by the owner", "--force", cwd=top, check=False)
                    run("gh", "pr", "edit", number, "--add-label", "merged-alone", cwd=top, check=False)
                    return None, "merged by shipit", True, True
        verdicts[tid] = (key, verdict)
        return verdict

    def look(again):
        """Read main, plan.md and the PRs. Start each session that can start now. Return the data of the summary."""
        # Read the PRs before main. A PR that merges between the two then shows as open, and its files stay held for one more look.
        open_prs = json.loads(run("gh", "pr", "list", "--state", "open", "--limit", "100", "--json", "number,headRefName,headRefOid,url,files,isDraft", cwd=top))
        run("git", "fetch", "-q", "--prune", "origin", cwd=top)
        if not again and run("git", "branch", "--show-current", cwd=top) == "main":
            run("git", "merge", "-q", "--ff-only", "origin/main", cwd=top, check=False)  # only at the start. Changes of the owner -> main stays
        for ref in run("git", "for-each-ref", "--format=%(refname:short) %(upstream:track)", "refs/heads", cwd=top).splitlines() if not again else []:
            if ref.endswith(" [gone]"):
                drop_merged(ref.split()[0], top)

        main_plan = run("git", "show", "origin/main:plan.md", cwd=top)
        waits = False  # True while shipit can still move a PR without the owner: then the run does not end yet
        plan_notes = []
        local = run("git", "for-each-ref", "--format=%(refname:short)", f"refs/heads/{PLAN_BRANCH}*", cwd=top).splitlines()
        on_github = [p["headRefName"] for p in open_prs if p["headRefName"].startswith(PLAN_BRANCH)]
        for branch in sorted({*local, *on_github}):
            n = branch[len(PLAN_BRANCH):]
            if not n.isdigit():
                continue  # not a branch of /irs:ready (for example plan-chunk-3-backup)
            pr = next((p for p in open_prs if p["headRefName"] == branch), None)
            if plan_landed(main_plan, int(n)) and (branch not in local or drop_merged(branch, top)):
                continue
            if pr:
                ok, why = plan_pr.merge(pr, top, timeout=0)
                waits = waits or ok or "checks: not done" in why  # after a merge here, the next look reads the new main
                if ok:
                    plan_notes.append({"item": f"chunk {n}", "state": "plan merged", "detail": f"{why}: merged by shipit; the items of the chunk start at the next look"})
                elif "checks: not done" in why:
                    plan_notes.append({"item": f"chunk {n}", "state": "plan PR, checks run", "detail": f"#{pr['number']}: shipit merges it when its checks pass"})
                else:
                    plan_notes.append({"item": f"chunk {n}", "state": "plan PR", "detail": f"{why}. shipit did not merge it: review and merge it; then the items of the chunk start"})
            elif plan_landed(main_plan, int(n)):
                plan_notes.append({"item": f"chunk {n}", "state": "old plan branch", "detail": f"the plan of chunk {n} is on main, but {branch} has commits that shipit cannot find in a merged PR, so it keeps the branch. You need nothing from it: git branch -D {branch}"})
            else:
                plan_notes.append({"item": f"chunk {n}", "state": "no plan PR", "detail": f"git push -u origin {branch} && gh pr create --head {branch} --fill; shipit merges it at the next look"})
        for pr in open_prs:  # another PR of only plan text, for example "Plan: T-57 done" (owner: docs-only PRs merge automatically)
            branch = pr["headRefName"]
            if branch.startswith(PLAN_BRANCH) or re.match(r"t-\d+-", branch) or pr.get("isDraft") or not pr.get("files"):
                continue  # an item PR goes through automerge.py
            if not all(plan_pr.plan_file(f["path"]) for f in pr["files"]):
                continue
            ok, why = plan_pr.merge(pr, top, timeout=0)
            waits = waits or ok or "checks: not done" in why
            if ok:
                plan_notes.append({"item": f"PR {why}", "state": "docs merged", "detail": f"{branch}: only plan text, merged by shipit"})
            elif "checks: not done" not in why:
                plan_notes.append({"item": f"PR #{pr['number']}", "state": "docs PR", "detail": f"{why}. shipit did not merge it: review and merge it"})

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

        def pr_here(tid):
            return next((p for p in open_prs if p["headRefName"].startswith(f"t-{tid[2:]}-")), None)

        done = {t for t, i in items.items() if i["done"]} | merged
        ahead = {t: a for t, a in find_ahead(chunks, wave, done, {t for t in wave if t not in elsewhere and pr_here(t)}).items() if t not in elsewhere and not pr_here(t)}
        root, commons, base, wt = {}, {}, {}, {}  # per item: repo main folder, git common dir, start ref, worktree
        for tid in [*wave, *ahead]:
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

        def saved_pr(tid):
            """The PR of the item that a run saw open. A later run must know it: the owner merges after the end of the run.
            The file names the plan: another plan can build an item with the same number in the same repo."""
            try:
                saved = json.loads((shipit(tid) / "pr").read_text())
            except (OSError, ValueError):
                return ""
            return str(saved.get("pr", "")) if isinstance(saved, dict) and saved.get("plan") == this_full else ""

        def line_changed(tid):
            """True when the plan.md line of the item on main differs from the line that its planning session read."""
            path = shipit(tid) / "planned-line"
            return path.exists() and path.read_text().strip() != items[tid]["line"].strip()

        def planned_on(tid):
            path = shipit(tid) / "planned-on"
            return path.read_text().strip() if path.exists() else ""

        def extra_files(tid):
            """The changes that keep a folder, so the owner sees at once if they are worth something."""
            found = run("git", "status", "--porcelain", cwd=wt[tid], check=False).splitlines()
            return f". Not committed there: {', '.join(x.strip() for x in found[:3])}{' ...' if len(found) > 3 else ''}" if found else ""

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
        new, planned, here = [], [], {}
        for tid in [t for t in wt if t not in ahead]:
            if tid in elsewhere:
                pr = next((p for p in other_prs.get(tid, []) if p["state"] == "OPEN"), None)
            else:
                pr = pr_here(tid)
            if tid in jobs:
                continue
            if pr:
                busy[tid] = {(root[tid], f) for f in compared(f["path"] for f in pr["files"])}
                if not ended.get(tid, {}).get("state", "").startswith("PR"):  # not built by this run
                    ended[tid] = {"item": tid, "state": "PR open", "detail": f"{pr['url'] if tid in elsewhere else '#' + str(pr['number'])}: review and merge it"}
                    run("git", "worktree", "remove", str(wt[tid]), cwd=root[tid], check=False)  # no --force: git keeps a folder with changes that are not committed
                had_pr[tid] = str(pr.get("number") or pr["url"])
                if saved_pr(tid) != had_pr[tid]:
                    shipit(tid).mkdir(parents=True, exist_ok=True)
                    (shipit(tid) / "pr").write_text(json.dumps({"plan": this_full, "pr": had_pr[tid]}))
                if tid not in elsewhere:
                    here[tid] = pr
            elif (number := had_pr.get(tid) or saved_pr(tid)) and tid not in alone:
                had_pr[tid] = number
                state = run("gh", "pr", "view", number, "--json", "state", cwd=root[tid], check=False)
                if '"MERGED"' in state:
                    ended[tid] = {"item": tid, "state": "not checked", "detail": f"its PR is merged, but plan.md does not show it. Check {tid} in plan.md with a small PR"}
                elif '"CLOSED"' in state:
                    (shipit(tid) / "pr").unlink(missing_ok=True)  # so the next run builds it again
                    ended[tid] = {"item": tid, "state": "PR closed", "detail": "its PR was closed without a merge. The next start of /irs:shipit builds it again"}
                else:  # gh failed (network): never build it again on a doubt. The next look asks again
                    waits = True
                    ended.setdefault(tid, {"item": tid, "state": "PR open", "detail": f"#{number}: shipit cannot read its state now"})
            elif tid in ended:
                continue
            elif wt[tid].exists() and (shipit(tid) / "report.md").exists():
                report = shipit(tid) / "report.md"
                result = fact(report.read_text(), "result")
                summary.append({"item": tid, "state": "not clean", "detail": f"{stopped_next(tid, result, wt[tid])} (report: {report})"})
            elif (wt[tid] / "IMPLEMENTME.md").exists():
                planned.append(tid)
            elif wt[tid].exists() and lost_build(wt[tid], base[tid], planned_on(tid)):  # the build ended after it removed IMPLEMENTME.md (build step 7)
                summary.append({"item": tid, "state": "not clean", "detail": f"{wt[tid]} has work of a build, but no report.md, no IMPLEMENTME.md and no PR: "
                                f"ask Claude there to finish it and open the PR. To build it from zero: git worktree remove --force {wt[tid]}{extra_files(tid)}"})
            else:
                new.append(tid)

        stopping = stop_file.exists()
        # An item takes a place from its first session until its PR is merged or closed.
        # A plan made ahead takes no place: else four PRs that wait would stop it. But never more than LIMIT sessions run.
        full = lambda: len(jobs) >= LIMIT or len(jobs.keys() - ahead.keys()) + len(busy.keys() - jobs.keys()) >= LIMIT  # noqa: E731
        no_place = f"{LIMIT} items already run or wait for your merge; it starts when a place is free"

        def owner_first(tid, text):
            """The summary line of a plan that waits for the owner, or None."""
            if not questions_none(text):  # keep the draft: the owner answers its questions in the worktree, and the next look builds it
                return {"item": tid, "state": "needs you", "detail": f"answer the questions: run /irs:implementme {tid}{plan_arg(tid)} in {wt[tid]}; then /irs:shipit in {top}. Found under Questions: {' '.join(questions(text).split())[:300]}"}
            if problem := bad_touch(text):
                return {"item": tid, "state": "needs you", "detail": f"the plan does not say which files it changes: {problem}. Correct it in {wt[tid] / 'IMPLEMENTME.md'}; then /irs:shipit in {top}"}
            if approve_plans and tid in planned_here:
                return {"item": tid, "state": "approve plan", "detail": f"read {wt[tid] / 'IMPLEMENTME.md'} (edits: /irs:implementme {tid}{plan_arg(tid)} in that folder), then run /irs:shipit again"}

        for tid in planned:
            text = (wt[tid] / "IMPLEMENTME.md").read_text()
            files = {(root[tid], f) for f in touch_files(text)}
            other = next((o for o in busy if busy[o] & files), None)
            if wait_for := owner_first(tid, text):
                summary.append(wait_for)
            elif other:
                summary.append({"item": tid, "state": "held", "detail": f"edits the same files as {other}; it starts when the PR of {other} is merged"})
            elif stopping:
                continue
            elif full():
                summary.append({"item": tid, "state": "waiting", "detail": no_place})
            elif plan_stale(wt[tid], base[tid], text, planned_on(tid)) or line_changed(tid):
                if lost_build(wt[tid], base[tid], planned_on(tid)):
                    summary.append({"item": tid, "state": "not clean", "detail": f"{wt[tid]} has changes of a build that are not committed, and main changed its plan: "
                                    f"ask Claude there to finish it and open the PR. To build it from zero: git worktree remove --force {wt[tid]}{extra_files(tid)}"})
                else:
                    new.append(tid)  # main changed a file that the plan names, or the line of the item: plan it again
            elif not earlier_build(wt[tid], base[tid], planned_on(tid)) and not move_to(wt[tid], base[tid]):
                summary.append({"item": tid, "state": "needs you", "detail": f"git cannot put {wt[tid]} on main: look at `git status` there. It can have changes that are not committed"})
            else:
                # A PR in this repo also checks each item that merged in another repo: the same line in each PR, so no conflict.
                ticks = f" tick {','.join(tick)}" if tick and tid not in elsewhere else ""
                start(tid, "build", build_item, wt[tid], root[tid], f"/irs:shipit wave-item{ticks}", shipit(tid) / "wave-shipit.json", files=files)
                busy[tid] = files
        for tid in ahead:
            if tid in jobs or tid in ended:
                continue
            if (wt[tid] / "IMPLEMENTME.md").exists():
                ready = {"item": tid, "state": "planned", "detail": f"its plan is ready; it builds when the PR of {ahead[tid]} is merged"}
                summary.append(owner_first(tid, (wt[tid] / "IMPLEMENTME.md").read_text()) or ready)
            elif not wt[tid].exists() and not (shipit(tid) / "report.md").exists():
                ref = f"origin/{pr_here(ahead[tid])['headRefName']}"
                # An IMPLEMENTME.md in that PR would look like the plan of this item.
                if automerge.git(top, "rev-parse", "-q", "--verify", ref) and automerge.git(top, "cat-file", "-e", f"{ref}:IMPLEMENTME.md") is None:
                    base[tid] = ref
                    new.append(tid)
        def prepare(tid):
            """A new worktree on the start commit of the item, for its planning session."""
            old = wt[tid] / "IMPLEMENTME.md"
            before = old.read_text() if old.exists() else ""  # the owner can have answered its questions
            if wt[tid].exists():
                remove(wt[tid], root[tid])
            else:  # the owner deleted the folder: git still lists the worktree, and its empty branch is still there
                run("git", "worktree", "remove", "--force", str(wt[tid]), cwd=root[tid], check=False)
                for branch in run("git", "for-each-ref", "--format=%(refname:short)", f"refs/heads/t-{tid[2:]}-*", cwd=root[tid]).splitlines():
                    run("git", "branch", "-d", branch, cwd=root[tid], check=False)  # -d keeps a branch that has commits
            # Another plan can have a live item with this number in the same repo: then its record stays.
            others = [p for p in wt[tid].parent.glob(f"*{tid}") if p != wt[tid]]
            if (shipit(tid) / "report.md").exists() and not others:  # of an earlier build, or of an item with this number in the plan of another repo
                shipit(tid).rename(shipit(tid).with_name(f"{tid}.old-{time.strftime('%Y%m%d-%H%M%S')}"))
            run("git", "worktree", "add", "-q", "--detach", str(wt[tid]), base[tid], cwd=root[tid])
            shipit(tid).mkdir(parents=True, exist_ok=True)
            if before:
                (shipit(tid) / "IMPLEMENTME.before.md").write_text(before)
            (shipit(tid) / "planned-on").write_text(run("git", "rev-parse", "HEAD", cwd=wt[tid]))
            (shipit(tid) / "planned-line").write_text(items[tid]["line"])
            planned_here.add(tid)

        for tid in new if not stopping else []:
            if tid in ahead and len(jobs) >= LIMIT:
                continue
            if tid not in ahead and full():
                summary.append({"item": tid, "state": "waiting", "detail": no_place})
                continue
            try:
                prepare(tid)
            except Stop as e:  # git cannot use this folder. The other items continue
                summary.append({"item": tid, "state": "needs you", "detail": f"git cannot make {wt[tid]}: {e}"})
                continue
            add_dir = plan_top if tid in elsewhere else None  # the headless session can then read plan.md and the ADRs there
            start(tid, "plan", claude, wt[tid], "wave-implementme", f"/irs:implementme {tid} wave{plan_arg(tid)}", shipit(tid) / "wave-implementme.json", IMPLEMENTME_ENV, add_dir)

        summary += ended.values()
        merged_one = False
        for tid, pr in here.items() if not stopping else []:
            if tid in jobs:
                continue
            entry = next(s for s in summary if s["item"] == tid)
            entry["detail"] = entry["detail"].split(" | ")[0]
            try:
                state, note, merge, more = care(tid, pr, shipit(tid), {tid} | set(tick), merged_one)
            except Exception as e:  # an agent wrote some of these files. One bad file must not stop the other items, and it is never a yes
                state, note, merge, more = None, f"you review it: the check of shipit failed: {type(e).__name__}: {e}", False, isinstance(e, Stop)  # a command that failed (network): ask again
            waits = waits or more
            if state and (state != "PR" or entry["state"] != "PR open"):
                entry["state"] = state
            entry["detail"] += f" | {note}" if note else ""
            if merge:
                entry["state"], merged_one, ended[tid] = "merged", True, entry
        carried = any(e["state"].startswith(("PR", "merged")) and "shipit" in sessions.get(t, {}) and t not in elsewhere for t, e in ended.items())  # a PR in this repo checks the tick items
        for tid in tick:
            detail = "the PRs of this run check it in plan.md" if carried else "no PR of this run checks it in plan.md: the next PR of an item here does, or check it by hand"
            summary.append({"item": tid, "state": f"merged in {elsewhere[tid]}", "detail": detail})
        order = {t: i for i, t in enumerate(wave)}
        summary.sort(key=lambda s: order.get(s["item"], -1))
        for s in summary:
            say(s["item"], s["state"], s["detail"])
        return {"approve_plans": approve_plans, "chunk_reports_needed": [n for n in finished if not (common / "shipit" / f"chunk-{n}.md").exists()], "items": summary}, waits, merged_one

    out, errors, quiet, problem = None, 0, None, ""  # errors: looks in sequence that ended with an error of this script. quiet: since when no session runs
    while True:
        for tid in [t for t in jobs if jobs[t]["future"].done()]:
            job = jobs.pop(tid)
            try:
                end_job(tid, job)
            except Exception as e:  # one bad session must not end the run
                ended[tid] = {"item": tid, "state": "failed", "detail": f"shipit could not read the result of the session: {type(e).__name__}: {e}. Folder: {job['wt']}"}
        try:
            out, waits, merged_one = look(out is not None)
        except Exception as e:
            if out is None:
                raise
            errors = 0 if isinstance(e, Stop) else errors + 1
            if errors == 10:  # it does not go away by itself
                say("wave", "failed", f"shipit stopped: {type(e).__name__}: {e}")
                raise
            problem = str(e) if isinstance(e, Stop) else f"{type(e).__name__}: {e}"
            say("wave", "paused", problem)  # the next look tries again
            waits, merged_one = True, False
        else:
            said.pop("wave", None)
            errors, problem = 0, ""
        if merged_one:
            quiet = None
            continue  # look at once: the next items can start
        if jobs:
            quiet = None
            wait([j["future"] for j in jobs.values()], timeout=POLL, return_when="FIRST_COMPLETED")
            continue
        if not waits or stop_file.exists():
            break  # only the owner can move the work now: report
        quiet = quiet or time.monotonic()  # monotonic: a sleep of the Mac does not count
        if time.monotonic() - quiet >= WAIT_LIMIT:
            out["items"].append({"item": "wave", "state": "paused", "detail": f"shipit waited {WAIT_LIMIT // 60} minutes for GitHub and stopped"
                                 f"{': ' + problem if problem else ''}. Run /irs:shipit again later: it continues"})
            break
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
