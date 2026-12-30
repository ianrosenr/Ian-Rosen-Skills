"""The wave of shipit: builds each item that can start, and keeps the open PRs up to date. ship.py starts it in the main folder of the app repo.

A wave is the unchecked items of ready chunks whose `after:` items are all checked on main.
Each item gets its own git worktree, one fresh headless session that plans it (rules/modes/planner-wave.md), and then build.py, which builds it.
An item builds when its own IMPLEMENTME.md is ready. It does not wait for the other items.
An item whose `touch` files overlap an item that builds or has an open PR waits until that PR is merged.
The script looks at GitHub every POLL seconds. After each merge by shipit, it starts each item that can now start.
At most LIMIT items run or wait for a merge at the same time.
An item whose only open `after:` item has a PR is planned ahead, on the code of that PR. It builds after the merge, from main.
After each merge it puts the newest main into each other open PR of an item (update_branch).
It ends when no session runs and only the owner can move the work: each PR waits for the owner, or for nothing.
It waits for GitHub (checks, an update, a merge) at most WAIT_LIMIT seconds with no session. Then it returns its summary.
After the owner merges, the next /irs:shipit starts the items that can start then.
Only one wave runs for one GitHub repo (one_wave), also from a second clone.
It merges a PR when automerge.py finds no reason for the owner. The file `.git/irs-owner-merges` turns that off: then it only writes what it would merge.
Progress: the terminal and `.git/shipit/wave.log`. To stop it: Ctrl+C, or create the file `.git/shipit/wave-stop`. Then the running agents finish, and no new one starts.
A build that stopped continues at its next step in the next run.
An item marked `(repo: <name>)` builds in the clone `../<name>` next to this repo, with its issue and PR there.
Once that PR merges, it counts as done, and the next PRs here check it in plan.md.
The script never changes the files in the main folder after its start, so the owner can plan the next chunk there.
/irs:ready opens and merges a plan PR for each chunk (branch `plan-chunk-N`). The items of the chunk start after that merge.
A plan PR that is still open merges here when plan_pr.py allows it. Else it waits for the owner.
Each other open PR of only plan text (not an item PR, not a draft) merges the same way.
"""

import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path

import automerge
import decisions_md
import drafts
import plan_pr
import providers
from failure_report import fact, failure_report, save_failure_report, stopped_next
from implementme_md import bad_touch, compared, questions, questions_none, touch_files, warnings
import holds
from item_prs import ItemPrs
from wave_report import HELD
from plan_input import plan_input
from plan_md import find_ahead, find_wave, parse_plan
from run_record import BUILT, OUTDATED, PR, SETTLED, archive, can_continue, corrected, read_json, write_json
from run_record import result as build_result
from sessions import headless, session, stop_all
from shell import Stop, common_dir, run, stop
from run_lock import one_wave
from worktrees import drop_merged, earlier_build, lost_build, make_branch, move_to, plan_changes, plan_stale, remove

BUILD = [sys.executable, str(Path(__file__).resolve().with_name("build.py"))]  # the program that builds one item
CHECKS = {"checks: pass": "PR", "checks: none": "PR, no CI", "checks: failed": "PR, CI failed"}  # the checks line of a build -> the state of the item
# Seconds between two looks at GitHub.
POLL = 30
# Seconds that the run waits for GitHub (checks, an update with main, a merge) when no session runs. Then it reports.
WAIT_LIMIT = 1200
LIMIT = 4  # items at the same time: each one that runs, and each PR that waits for the owner


def built_on(needs):
    return f"it is built and reviewed; its PR opens when the PR of {needs} is merged"


def build_line(tid, result):
    """The summary line of a build that opened no PR."""
    return {"item": tid, "state": result["state"], "detail": f"{result.get('reason', '')}. {result.get('next', '')}"}


def plan_notes(path):
    """The notes in the reply of a planning session, or []. A reply of another form is one note, so nothing is lost."""
    said = str((read_json(path) or {}).get("result") or "").strip()
    try:
        notes = json.loads(said[said.index("{"):said.rindex("}") + 1])["notes"]
        return [str(n) for n in notes]
    except (ValueError, KeyError, TypeError):
        return [said] if said else []


def run_wave(show=lambda tid, state, detail, name="": None, started=lambda stop_file: None):
    """Run one wave to its end. Return its summary. show: gets each progress line. started: is called when this run has the lock."""
    top = Path(run("git", "rev-parse", "--show-toplevel"))
    common = (top / run("git", "rev-parse", "--git-common-dir", cwd=top)).resolve()
    if (top / run("git", "rev-parse", "--git-dir", cwd=top)).resolve() != common:
        stop("This is a worktree. Run /irs:shipit in the repo's main folder.")
    log, stop_file = common / "shipit" / "wave.log", common / "shipit" / "wave-stop"
    log.parent.mkdir(exist_ok=True)
    this_full = run("gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner", cwd=top)
    one_wave(this_full, top, log, stop_file)
    stop_file.unlink(missing_ok=True)
    started(stop_file)
    began = time.time()
    worktrees = top.parent / f"{top.name}-worktrees"
    this_repo = this_full.split("/")[-1]
    # An item built in another repo: its PR body says this line (build.py). Several apps can share
    # that repo and reuse T-numbers, so the line, not the branch name, tells that the PR is for this plan.
    marker = f"plan.md is in {this_full}."

    pool = ThreadPoolExecutor(max_workers=32)
    jobs = {}  # item -> its session that runs now: kind ("plan" or "build"), future, folders
    ended = {}  # item -> the summary line of an item that this run does not start again
    sessions = {}  # item -> {"implementme": stats, "shipit": stats}
    planned_here, had_pr, said = set(), {}, {}  # had_pr: item -> the number or URL of its PR
    names = {}  # item -> its name in plan.md
    item_prs = ItemPrs(top, common, worktrees)

    def say(tid, state, detail):
        """Add a line to the progress file when the state of an item changes."""
        if said.get(tid) != (state, detail):
            said[tid] = (state, detail)
            show(tid, state, detail, names.get(tid, ""))
            with log.open("a") as f:  # with the offset: the Mac can change its time zone during a run
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S %z')} {tid}: {state}: {detail}\n")

    def warn(text):
        say("wave", "warning", text)  # stdout has only the result of the run

    def build_item(wt, run_dir, ticks, on=None):
        """Runs in a thread: build.py builds the item, opens its PR and waits for the checks. Return (its output, result.json)."""
        (run_dir / "result.json").unlink(missing_ok=True)  # of the run that stopped
        command = [*BUILD, "--wave", "--stop-file", str(stop_file), *(["--tick", ",".join(ticks)] if ticks else []), *(["--on", on] if on else [])]
        stdout, stderr, _ = session(command, wt, dict(os.environ), None)  # no time limit: build.py has one for each agent
        (run_dir / "build.log").write_text(stdout + stderr)
        return stderr or stdout, build_result(run_dir)

    def end_job(tid, job):
        """Write the summary line of a session that ended."""
        wt, root, run_dir = job["wt"], job["root"], job["run_dir"]

        def save_failure(problem, result):
            text = failure_report(job["repo"], tid, job["line"], problem, result[1], None, result[2], run_dir)
            return save_failure_report(text, run_dir, f"{time.strftime('%Y-%m-%d')}-{job['repo']}-{tid}")

        if job["kind"] == "plan":
            result = job["future"].result()
            sessions.setdefault(tid, {})["implementme"] = result[2]
            if result[2].get("why"):
                say(tid, f"note, {providers.name(result[2]['provider'])} wrote its plan", result[2]["why"])
            if not (wt / "IMPLEMENTME.md").exists():
                saved = save_failure("implementme wrote no IMPLEMENTME.md", result)
                ended[tid] = {"item": tid, "state": "failed", "detail": f"implementme wrote no IMPLEMENTME.md: {result[1]} ({saved})"}
                remove(wt, root)
            elif not result[0]:
                make_branch(wt, tid, job["line"])
                ended[tid] = {"item": tid, "state": "failed", "detail": f"the planning session ended with an error: {result[1]}. Its plan can be incomplete: read {wt / 'IMPLEMENTME.md'}. "
                              f"The next /irs:shipit builds it. To plan it again first: git worktree remove --force {wt}"}
            elif others := [x for x in run("git", "status", "--porcelain", cwd=wt).splitlines() if not x.endswith("IMPLEMENTME.md")]:
                ended[tid] = {"item": tid, "state": "failed", "detail": f"the planning session changed other files than IMPLEMENTME.md: {', '.join(x.strip() for x in others[:5])}. Look at {wt}. "
                              f"To plan the item again: git worktree remove --force {wt}"}
            else:
                make_branch(wt, tid, job["line"])
                write_json(run_dir / "plan-notes.json", {"notes": plan_notes(run_dir / "wave-implementme.json")})
                for d in decisions_md.paste_file(wt / "IMPLEMENTME.md", job["plan"]):
                    say(tid, "warning, its plan names a decision that is not in force", d)
                for problem in warnings((wt / "IMPLEMENTME.md").read_text(), wt):
                    say(tid, "warning, its plan is not in the fixed form", problem)
            return
        output, result = job["future"].result()
        state = result.get("state")
        if not state:  # build.py did not start, or something killed it
            last = output.strip().splitlines()[-1] if output.strip() else "no output"
            saved = save_failure("the build gave no result", (False, output[-400:], {}))
            ended[tid] = {"item": tid, "state": "failed", "detail": f"the build gave no result: {last} ({saved}; folder: {wt})"}
            return
        sessions.setdefault(tid, {})["shipit"] = {"usd": result.get("usd", 0), "minutes": result.get("minutes")}
        if state == PR:
            checks = result.get("checks", "")
            name = next((name for start, name in CHECKS.items() if checks.startswith(start)), "PR, CI not done")
            ended[tid] = {"item": tid, "state": name, "detail": result["url"] if name == "PR" else f"{result['url']}: {checks}"}
            run("git", "worktree", "remove", "--force", str(wt), cwd=root, check=False)
        elif state == BUILT:
            ended[tid] = {"item": tid, "state": "planned", "detail": built_on(job["needs"])}
        elif state == OUTDATED:  # the next look plans it again, from main
            say(tid, "planned again", result.get("reason", ""))
            remove(wt, root)
        else:
            ended[tid] = build_line(tid, result)
        for note in result.get("security_notes") or []:
            say(tid, "SECURITY, found outside the task (it is not in the PR)", note)

    def look(again):
        """Read main, plan.md and the PRs. Start each session that can start now. Return the data of the summary."""
        # Read the PRs before main. A PR that merges between the two then shows as open, and its files stay held for one more look.
        open_prs = json.loads(run("gh", "pr", "list", "--state", "open", "--limit", "100", "--json", "number,headRefName,headRefOid,url,files,isDraft,isCrossRepository,body", cwd=top))
        run("git", "fetch", "-q", "--prune", "origin", cwd=top)
        if not again and run("git", "branch", "--show-current", cwd=top) == "main":
            run("git", "merge", "-q", "--ff-only", "origin/main", cwd=top, check=False)  # only at the start. Changes of the owner -> main stays
        for ref in run("git", "for-each-ref", "--format=%(refname:short) %(upstream:track)", "refs/heads", cwd=top).splitlines() if not again else []:
            if ref.endswith(" [gone]"):
                drop_merged(ref.split()[0], top)

        drafts.promote_all(top, common, open_prs, warn)  # a PR of shipit whose checks passed since its build
        main_plan = run("git", "show", "origin/main:plan.md", cwd=top)
        plan_notes, waits = plan_pr.merge_open(open_prs, main_plan, top)  # waits: True while shipit can still move a PR without the owner. Then the run does not end yet

        chunks = parse_plan(main_plan)
        items = {i["id"]: i for c in chunks for i in c["items"]}
        names.update({t: i["name"] for t, i in items.items()})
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
                drafts.promote_all(clones[name], common_dir(clones[name]), [{"number": int(p["url"].rsplit("/", 1)[-1])} for p in other_prs[tid] if p["state"] == "OPEN"], warn)
        for clone in clones.values():  # never checkout or pull there: its main folder can have the owner's changes
            run("git", "fetch", "-q", "--prune", "origin", cwd=clone)
        merged = {t for t, prs in other_prs.items() if any(p["state"] == "MERGED" for p in prs)}
        wave, summary, finished, tick = find_wave(chunks, merged)
        ticks = [f"{t}={elsewhere[t]}#{next(p['url'].rsplit('/', 1)[-1] for p in other_prs[t] if p['state'] == 'MERGED')}" for t in tick]
        summary += plan_notes
        plan_top = worktrees / "plan"  # the sessions of other repos read plan.md and the ADRs of origin/main here
        if any(t in elsewhere for t in wave):
            if plan_top.exists():
                run("git", "checkout", "-q", "--detach", "origin/main", cwd=plan_top)
            else:
                run("git", "worktree", "add", "-q", "--detach", str(plan_top), "origin/main", cwd=top)
        approve_plans = (common / "irs-approve-plans").exists() or (common / "irs-review").is_file()  # irs-review: the old name. A folder is from an old hook

        def pr_here(tid):
            return next((p for p in open_prs if p["headRefName"].startswith(f"t-{tid[2:]}-") and not p.get("isCrossRepository")), None)  # anyone can name the branch of a fork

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

        def build_again(tid):
            """True when the plan of a failed item was corrected before this run, and no chat of the item works now.
            A correction during the run waits for the next run: a chat can still write the plan."""
            chats = os.environ.get("IRS_CHATS_FILE")  # shipit home writes there the items whose chat works, at each change
            return not (chats and tid in (read_json(Path(chats)) or {}).get("items", [])) and bool(corrected(shipit(tid), wt[tid])) and (wt[tid] / "IMPLEMENTME.md").stat().st_mtime < began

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
            say(tid, "started", "planning" if kind == "plan" else "build")

        for tid, e in ended.items():
            if e["state"].startswith("PR") and (tid in merged or items.get(tid, {}).get("done")):
                e["state"] = "merged"
            elif e["state"] == "planned" and tid not in ahead:
                e["state"] = ""  # it was built on a PR that is not open any more
        for tid in [t for t, e in ended.items() if not e["state"]]:
            del ended[tid]
        # An item that builds now or has an open PR -> the files that it changes. No other item can change them now.
        busy = {t: j["files"] for t, j in jobs.items() if j["kind"] == "build"}
        # At most one item is built on each open PR, and none on that item: its own `after:` items wait (find_ahead).
        on_top = {ahead[t]: t for t in ahead if (t in busy or (wt[t].exists() and (read_json(shipit(t) / "state.json") or {}).get("on")))}
        for tid in on_top.values():
            if tid not in busy and can_continue(shipit(tid)):
                busy[tid] = {(root[tid], f) for f in touch_files((shipit(tid) / "IMPLEMENTME.md").read_text())} if (shipit(tid) / "IMPLEMENTME.md").exists() else set()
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
                    ended[tid] = {"item": tid, "state": "PR open", "detail": pr["url"]}
                    run("git", "worktree", "remove", str(wt[tid]), cwd=root[tid], check=False)  # no --force: git keeps a folder with changes that are not committed
                had_pr[tid] = str(pr.get("number") or pr["url"])
                if saved_pr(tid) != had_pr[tid]:
                    shipit(tid).mkdir(parents=True, exist_ok=True)
                    (shipit(tid) / "pr").write_text(json.dumps({"plan": this_full, "pr": had_pr[tid]}))
                if tid not in elsewhere:
                    here[tid] = pr
            elif (number := had_pr.get(tid) or saved_pr(tid)) and tid not in item_prs.alone:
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
            elif wt[tid].exists() and can_continue(shipit(tid)):  # a build that stopped or failed: build.py continues at the next step
                planned.append(tid)
            elif build_again(tid):  # the plan of a failed build is corrected: build.py starts from zero
                planned.append(tid)
            elif wt[tid].exists() and build_result(shipit(tid)).get("state") in SETTLED:
                summary.append(build_line(tid, build_result(shipit(tid))))
            elif wt[tid].exists() and (shipit(tid) / "report.md").exists():  # a build of shipit 1
                report = shipit(tid) / "report.md"
                result = fact(report.read_text(), "result")
                summary.append({"item": tid, "state": "not clean", "detail": f"{stopped_next(tid, result, wt[tid])} (report: {report})"})
            elif (wt[tid] / "IMPLEMENTME.md").exists():
                planned.append(tid)
            elif wt[tid].exists() and lost_build(wt[tid], base[tid], planned_on(tid)):  # the build ended after it removed IMPLEMENTME.md
                summary.append({"item": tid, "state": "not clean", "detail": f"{wt[tid]} has work of a build, but no report.md, no IMPLEMENTME.md and no PR: "
                                f"ask your coding agent there to finish it and open the PR. To build it from zero: git worktree remove --force {wt[tid]}{extra_files(tid)}"})
            else:
                new.append(tid)

        stopping = stop_file.exists()
        # An item takes a place from its first session until its PR is merged or closed.
        # A plan made ahead takes no place: else four PRs that wait would stop it. But never more than LIMIT sessions run.
        full = lambda: len(jobs) >= LIMIT or len(jobs.keys() - {t for t in ahead if t in jobs and jobs[t]["kind"] == "plan"}) + len(busy.keys() - jobs.keys()) >= LIMIT  # noqa: E731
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
            go_on = can_continue(shipit(tid))
            plan = wt[tid] / "IMPLEMENTME.md"
            text = (plan if plan.exists() else shipit(tid) / "IMPLEMENTME.md").read_text()  # a build that is almost done has removed the first one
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
            elif line_changed(tid) or (not go_on and plan_stale(wt[tid], base[tid], text, planned_on(tid))):
                if lost_build(wt[tid], base[tid], planned_on(tid)):
                    summary.append({"item": tid, "state": "not clean", "detail": f"{wt[tid]} has work of a build, and main changed its plan: "
                                    f"ask your coding agent there to finish it and open the PR. To build it from zero: git worktree remove --force {wt[tid]}{extra_files(tid)}"})
                else:
                    new.append(tid)  # main changed a file that the plan names, or the line of the item: plan it again
            elif not go_on and not earlier_build(wt[tid], base[tid], planned_on(tid)) and not move_to(wt[tid], base[tid]):
                summary.append({"item": tid, "state": "needs you", "detail": f"git cannot put {wt[tid]} on main: look at `git status` there. It can have changes that are not committed"})
            else:
                # A PR in this repo also checks each item that merged in another repo: the same line in each PR, so no conflict.
                shipit(tid).mkdir(parents=True, exist_ok=True)
                start(tid, "build", build_item, wt[tid], shipit(tid), ticks if tid not in elsewhere else [], files=files)
                busy[tid] = files

        def build_on_pr(tid, text):
            """Start the build of an item on the open PR that it needs. Return False when it must wait for the merge."""
            needs, files = ahead[tid], {(root[tid], f) for f in touch_files(text)}
            if stopping or full() or line_changed(tid) or on_top.get(needs, tid) != tid or ended.get(needs, {}).get("state") not in ("PR", "PR open", "PR, no CI") or pr_here(needs).get("isDraft"):
                return False
            if any(busy[o] & files for o in busy if o not in (needs, tid)):
                return False
            if needs not in on_top:  # it starts now. Else it continues a build that stopped
                on = f"origin/{pr_here(needs)['headRefName']}"
                if plan_stale(wt[tid], on, text, planned_on(tid)) or earlier_build(wt[tid], on, planned_on(tid)) or not move_to(wt[tid], on):
                    return False
                (shipit(tid) / "planned-on").write_text(run("git", "rev-parse", "HEAD", cwd=wt[tid]))
            start(tid, "build", build_item, wt[tid], shipit(tid), [], planned_on(tid), files=files, needs=needs)
            busy[tid], on_top[needs] = files, tid
            return True

        for tid in ahead:
            if tid in jobs or tid in ended:
                continue
            result = build_result(shipit(tid)) if on_top.get(ahead[tid]) == tid else {}
            if result.get("state") in SETTLED and not build_again(tid):
                summary.append(build_line(tid, result))
            elif result.get("state") == BUILT:
                summary.append({"item": tid, "state": "planned", "detail": built_on(ahead[tid])})
            elif (wt[tid] / "IMPLEMENTME.md").exists():
                text = (wt[tid] / "IMPLEMENTME.md").read_text()
                if wait_for := owner_first(tid, text):
                    summary.append(wait_for)
                elif build_on_pr(tid, text):
                    continue
                else:
                    summary.append({"item": tid, "state": "planned", "detail": f"its plan is ready; it builds when the PR of {ahead[tid]} is merged"})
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
            elif shipit(tid).exists() and not others:
                archive(shipit(tid))  # a build that stopped, and its folder is gone: the new plan starts from zero
            run("git", "worktree", "add", "-q", "--detach", str(wt[tid]), base[tid], cwd=root[tid])
            shipit(tid).mkdir(parents=True, exist_ok=True)
            changed = ""
            if before:
                (shipit(tid) / "IMPLEMENTME.before.md").write_text(before)
                changed = plan_changes(wt[tid], before, planned_on(tid), (shipit(tid) / "planned-line"), items[tid]["line"])
            (shipit(tid) / "planned-on").write_text(run("git", "rev-parse", "HEAD", cwd=wt[tid]))
            (shipit(tid) / "planned-line").write_text(items[tid]["line"])
            planned_here.add(tid)
            needed = json.loads(run("gh", "pr", "view", str(pr_here(ahead[tid])["number"]), "--json", "number,title,body,files", cwd=top)) if tid in ahead else None
            other = {"plan_dir": plan_top, "plan_repo": this_full} if tid in elsewhere else {}
            return plan_input("planner-wave", wt[tid], tid, shipit(tid), needed=needed, earlier=before, changed=changed, **other)

        for tid in new if not stopping else []:
            if tid in ahead and len(jobs) >= LIMIT:
                continue
            if tid not in ahead and full():
                summary.append({"item": tid, "state": "waiting", "detail": no_place})
                continue
            try:
                text, added = prepare(tid)
            except Stop as e:  # git cannot use this folder. The other items continue
                summary.append({"item": tid, "state": "needs you", "detail": f"shipit cannot prepare {wt[tid]}: {e}"})
                continue
            add_dir = plan_top if tid in elsewhere else None  # the headless session can then read plan.md and the ADRs there
            start(tid, "plan", headless, wt[tid], "planner-wave", text, shipit(tid) / "wave-implementme.json", added, add_dir, plan=(plan_top if tid in elsewhere else wt[tid]) / "plan.md")

        summary += ended.values()
        merged_one = False
        for tid, pr in here.items() if not stopping else []:
            if tid in jobs:
                continue
            entry = next(s for s in summary if s["item"] == tid)
            entry["detail"] = entry["detail"].split(" | ")[0]
            try:
                state, note, merge, more = item_prs.care(tid, pr, shipit(tid), {tid} | set(tick), merged_one)
            except Exception as e:  # an agent wrote some of these files. One bad file must not stop the other items, and it is never a yes
                state, note, merge, more = None, f"you review it: the check of shipit failed: {type(e).__name__}: {e}", False, isinstance(e, Stop)  # a command that failed (network): ask again
            waits = waits or more
            if state and (state != "PR" or entry["state"] != "PR open"):
                entry["state"] = state
            entry["detail"] += f" | {note}" if note else ""
            if note == f"you review it: {'; '.join(item_prs.why.get(tid, []))}":
                entry["why"], entry["gaps"] = item_prs.why.get(tid, []), item_prs.gaps.get(tid, [])
            else:
                entry.pop("why", None)
            if merge:
                entry["state"], merged_one, ended[tid] = "merged", True, entry
        carried = any(e["state"].startswith(("PR", "merged")) and "shipit" in sessions.get(t, {}) and t not in elsewhere for t, e in ended.items())  # a PR in this repo checks the tick items
        for tid in tick:
            detail = "the PRs of this run check it in plan.md" if carried else "no PR of this run checks it in plan.md: the next PR of an item here does, or check it by hand"
            summary.append({"item": tid, "state": f"merged in {elsewhere[tid]}", "detail": detail})
        for s in summary:  # care() does not come to each PR, and the end of the run must not tell the owner to merge a held one
            pull = re.search(r"/pull/(\d+)", s["detail"]) if s["state"].startswith("PR") else None
            if not pull or HELD.search(s["detail"]):
                continue
            tid, number = s["item"], int(pull[1])
            if tid in elsewhere:  # the PR is in the other repo. Before shipit home sees it, its hold is still here, on the item
                hold = (holds.find(commons[tid], number=number) if tid in commons else None) or next((h for h in holds.load(common) if not h.get("pr") and holds.match(h, item=tid)), None)
            else:
                hold = holds.find(common, number=number, item=tid)
            if hold:
                s["detail"] += f" | {holds.said(hold)}"
        order = {t: i for i, t in enumerate(wave)}
        summary.sort(key=lambda s: order.get(s["item"], -1))
        for s in summary:
            say(s["item"], s["state"], s["detail"])
        return {"approve_plans": approve_plans, "chunk_reports_needed": [n for n in finished if not (common / "shipit" / f"chunk-{n}.md").exists()], "items": summary,
                "titles": dict(names)}, waits, merged_one

    def stop_jobs():
        """The owner wants the end now: stop each session. A build keeps its steps. A half-made plan is removed, so nothing builds it."""
        stop_all()
        for tid, job in jobs.items():
            wait([job["future"]], timeout=60)
            planned = job["kind"] == "plan"
            if job["future"].done() and not (planned and not job["future"].result()[0]):
                end_job(tid, job)
                ended.setdefault(tid, {"item": tid, "state": "paused", "detail": "its plan is ready. The next /irs:shipit builds it"})
            else:
                ended[tid] = {"item": tid, "state": "paused", "detail": "you stopped it"}
                if planned:
                    remove(job["wt"], job["root"])
        items = [s for s in (out or {}).get("items", []) if s["item"] not in jobs]
        return {"approve_plans": False, "chunk_reports_needed": [], **(out or {}), "items": items + [ended[t] for t in jobs if t in ended]}

    out, errors, quiet, problem = None, 0, None, ""  # errors: looks in sequence that ended with an error of this script. quiet: since when no session runs
    try:
        while True:
            for tid, job in jobs.items():
                if job["kind"] == "build" and (steps := (read_json(job["run_dir"] / "state.json") or {}).get("agents")):
                    say(tid, "runs", list(steps)[-1])  # impl-1, review-1, ...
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
    except KeyboardInterrupt:
        out = stop_jobs()
    for s in out["items"]:
        if s["item"] in sessions:
            s["sessions"] = sessions[s["item"]]
    return {**out, "repo": this_full, "folder": str(top)}
