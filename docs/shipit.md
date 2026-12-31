# How to use shipit

`/irs:shipit` turns the action items of your plan into pull requests (PRs). Agents write the code and review it. You read each PR and merge it. shipit merges small, proven changes that are not critical by itself (see [Automatic merges](#automatic-merges)). You can turn that off.

This guide tells you how to set up a repo for shipit, how to run it, and what to do with each result.

## Words in this guide

| Word | Meaning |
|---|---|
| plan.md | The file at the repo root that holds the vision, the decisions and the action items. `/irs:grill` and `/irs:architecture` write it. |
| Action item (item) | One line in plan.md, for example `- [ ] T-12: ...`. One item = one feature = one PR. Its id is `T-<n>`. |
| Chunk | A group of 2-10 items in plan.md. `/irs:ready` marks a chunk `status: ready`. shipit builds only items of ready chunks. |
| IMPLEMENTME.md | The exact instructions for one item: files to change, tests, decisions. `/irs:implementme` writes it. |
| `after:` mark | The end of an item line, for example `(after: T-10)`. It names the items that must be merged first. |
| Wave | The items that can start now: their chunk is ready, and every item in their `after:` mark is checked off on `main`. |
| Worktree | A second working folder for the same git repo, with its own branch. Each item in a wave gets one, so items do not change each other's files. |
| Headless session | A session of your provider (Claude Code, or another program: [providers.md](providers.md)) that runs without a chat window. It starts empty, so it costs less. |
| Run folder | `.git/shipit/T-<n>/`. shipit keeps the full record of each run here. It is never committed. |

## Before you start

You need:
- Claude Code with the `irs` plugin (see the README, section Install).
- `git`, and `gh` logged in (`gh auth status`).
- Node.js 18 or later (`node --version`). The security review needs it.
- A plan.md with a ready chunk, with its plan PR from `/irs:ready` merged. Run `/irs:grill`, `/irs:architecture` and `/irs:ready` first.

Set these rules on the `main` branch of your repo (GitHub: Settings -> Rules -> Rulesets):
1. Require a pull request before merging.
2. Require branches to be up to date before merging (the API calls this `strict_required_status_checks_policy`).
3. Require your test check to pass.

Why: shipit builds several items at the same time. Each PR passes its tests against the `main` it started from. Two PRs can pass alone and break `main` together. Example: two items that each add database migration number `0003`. Rules 2 and 3 make GitHub test each PR against the newest `main` before it merges.

> Warning: GitHub matches a required check by its exact name. Some workflows give a check a different name when the job is skipped (for example `test` on a docs-only PR and `test (app, python)` on a code PR). A required check that never appears blocks the PR for ever. Make sure your test check has the same name in all cases before you make it required.

## The three ways to run shipit

| You type | When | What it does |
|---|---|---|
| `/irs:shipit` with no IMPLEMENTME.md in the repo | The normal way. After you merged a plan PR. | Wave mode: builds the items of all ready chunks, at most 4 at the same time, one PR each. It reports when each PR waits for you. |
| `/irs:shipit` with IMPLEMENTME.md in the repo | After you wrote and read IMPLEMENTME.md with `/irs:implementme`. | Build mode: builds that one item. |
| `/irs:shipit <PR#>` | After you left review comments on a shipit PR. | Comment mode: fixes or answers each comment. |

### Start it in a terminal

shipit is a script. No Claude session runs it. In your repo folder, run:

```
shipit
```

Add a PR number to answer its comments, for example `shipit 42`. Add a setting to change only that setting, for example `shipit learn on`: this builds nothing.

`shipit` and `irs` are two small files that you make one time. `irs` starts each other skill, for example `irs grill chunk 3`:

```
mkdir -p ~/.local/bin && cd ~/.local/bin
printf '#!/bin/sh\nexec python3 "$HOME/.claude/plugins/marketplaces/irskills/skills/shipit/roles.py" "$@"\n' > irs
printf '#!/bin/sh\nexec python3 "$HOME/.claude/plugins/marketplaces/irskills/skills/shipit/roles.py" shipit "$@"\n' > shipit
chmod 755 irs shipit
```

`~/.local/bin` must be in your `PATH`. Without the files, use the long form: `python3 ~/.claude/plugins/marketplaces/irskills/skills/shipit/roles.py shipit`. You can also type `/irs:shipit` in Claude Code: a hook then shows this command with your folder and your args. This guide writes `/irs:shipit` for this command.

The script first installs the newest skills. It does each step itself: git, GitHub, the order of the steps, the PR text and the report. It starts a Claude session only for the work that needs judgment: write IMPLEMENTME.md, write code, review code, and write the `## Learn` section.

## Wave mode, step by step

1. Run `/irs:ready`, and merge its plan PR.
2. Run `/irs:shipit`.
3. For each item that can start, shipit:
   1. creates a worktree in the folder `<repo>-worktrees/T-<n>` next to your repo;
   2. starts a headless session that writes IMPLEMENTME.md (the rules: `rules/complete/planner-wave.md`);
   3. compares IMPLEMENTME.md with its template, and prints a warning for each difference. A warning stops nothing. Only a list of files that shipit cannot read stops the item;
   4. compares the files that the item will change with each item that builds or has an open PR. The same file -> the item waits for the merge of that PR, unless it builds on that PR. README files do not count. Two items that each add a file to a folder with the exact name `migrations` also wait for each other;
   5. builds the item (`build.py`): issue, code and tests, review and security review at the same time, at most two fixes with a review each, PR. Each agent is its own headless session.
4. The run ends when no session runs and only you can move the work: each PR waits for your review. Then shipit prints the cost, one line per item, and what you do next. The next section says more about each line.
5. Review each PR on GitHub and merge it (see "Merge the PRs of a wave").
6. Run `/irs:shipit` again. It updates the other open PRs and starts the items that can start now.

- While a PR waits for you, the script can plan, build and review one item that needs it. Its PR opens after the first PR merges.
- A PR that shipit merges itself (see "Automatic merges") starts the next items in the same run.
- The run waits for GitHub (checks, an update with main, its own merge) at most 20 minutes when no session runs (`WAIT_LIMIT` in `wave.py`). Then it ends with the line `wave: paused`.

- shipit keeps the Mac awake while a session runs, and for 15 minutes after it. A closed lid still lets the Mac sleep, and the run then pauses. It continues when the Mac wakes up.
- A session that runs for 2 hours is stopped, and its line says so (`SESSION_TIMEOUT` in `sessions.py`).
- Limit: at most 4 items run or wait for your merge at the same time (`LIMIT` in `wave.py`). Merge a PR, then run `/irs:shipit`, to free a place.
- Progress: the terminal shows one table that changes in place, with one row for each item. From another terminal: `tail -f .git/shipit/wave.log` in your repo folder. The text at the end of the run has three parts: `DONE`, `STARTS AFTER YOU MERGE` and `YOUR TURN` (each PR with its link and its merge command, and your own tasks). For each task that only you can do, an agent writes the steps one time and keeps them in `.git/shipit/owner-T-<n>.txt`. This costs money one time for each task. The full text is also in `.git/shipit/wave-result.txt`.
- One wave runs for one GitHub repo, also from a second clone. A second start stops and says what runs, where, and how to stop it. The lock file is `~/.claude/shipit/waves/<owner>--<repo>.lock`. The system frees it when the wave and each of its sessions end, also after a crash.
- Stop: press Ctrl+C one time. No new agent starts, and the agents that run come to their end. Press Ctrl+C a second time to stop them now. From another terminal: `touch .git/shipit/wave-stop` is the same as one Ctrl+C.
- Keep the terminal open while the run goes. A closed window stops the agents. Run `/irs:shipit` again after a stop, a crash or an error: each build continues at its next step. An agent that is done does not run again. The half-done work of an agent that you stopped stays on a git branch `old/...`, and that agent starts again.
- You can plan the next chunk in your repo folder at the same time. The script does not change your files there after its start. See [Answer questions while shipit builds](#answer-questions-while-shipit-builds).

Example: T-11, T-12 and T-13 each have `(after: T-10)`. shipit builds T-10 and plans T-11, then reports. You merge T-10 and run `/irs:shipit`. T-11, T-12 and T-13 then start at the same time.

## What each result means

To talk to Claude about an item, open `http://127.0.0.1:4747` (set it up one time with `irs home`). Each item has its own chat there ([home.md](home.md)).

| Result | Meaning | What to do |
|---|---|---|
| `PR` | The item passed review. Its PR is open. | Review the PR on GitHub and merge it. |
| `merged` | The PR of the item was merged during the run, by shipit or by you. The line says `merged by shipit` when you did not. | Nothing. |
| `planned` | The PR that it needs is still open. The line says if the item is only planned, or also built and reviewed. | Review and merge that PR. Then `/irs:shipit` opens the PR of this item, or builds it. |
| `PR, conflict` | The PR and `main` changed the same lines. | Nothing. The app shipit home corrects it by itself, and asks you only about a real decision ([home.md](home.md#when-a-pr-gets-a-conflict)). The app does not run -> `irs home`. |
| `PR, CI failed` | A check of the PR failed. | Nothing. The app shipit home corrects it by itself, and asks you only when it cannot ([home.md](home.md#when-a-check-of-a-pr-fails)). The app does not run -> `irs home`. |
| `PR open` | The item already has an open PR from an earlier run. | Review and merge that PR. |
| `plan PR` | The plan PR of a chunk is open. Its items wait for it. | Review and merge it. |
| `no plan PR` | A local `plan-chunk-<N>` branch has no PR. | Run the command in the line, then merge the PR. |
| `old plan branch` | The plan of the chunk is on `main`, but your local `plan-chunk-<N>` branch has commits that shipit cannot find in a merged PR. | Nothing. You need nothing from the branch -> run the command in the line. |
| `needs you` | implementme found a question it cannot answer (a gap in the plan, an item that is too big, an owner step). Its draft IMPLEMENTME.md stays in the worktree. | Open a session in `<repo>-worktrees/T-<n>` and run `/irs:implementme T-<n>`. It asks you each question and updates the draft. Then run `/irs:shipit` in your repo folder. A run that still goes builds it by itself. |
| `held` | The item changes a file that another item changes now, or that an open PR changes. | Merge the PR that the line names. Then run `/irs:shipit`. |
| `waiting` | 4 items already run or wait for your merge. | Merge a PR. Then run `/irs:shipit`. |
| `paused` | You stopped the item. For the item `wave`: shipit waited 20 minutes for GitHub and stopped. The line gives the reason. | Repair the reason (network, a Keychain window). Then `/irs:shipit` continues. |
| `approve plan` | `approve-plans on` is set. IMPLEMENTME.md is written and waits for you. | Read `<repo>-worktrees/T-<n>/IMPLEMENTME.md`. Then `/irs:shipit` builds it. A run still goes? Stop it first, or wait for its end. |
| `PR closed` | You closed the PR and did not merge it. | `/irs:shipit` builds the item again. You do not want the item: remove it from plan.md. |
| `not clean` | The review found problems after three rounds, or the reviewer changed the repo. There is no PR. | Do the step that the line gives. See [When a run is not clean](#when-a-run-is-not-clean). |
| `andon` | An agent stopped to ask, because nobody made a decision that it needs. There is no PR. | Answer the question: `/irs:implementme T-<n>` in `<repo>-worktrees/T-<n>`. Then `/irs:shipit` there. |
| `failing` | The implementer could not finish the item. There was no review, and there is no PR. | Read the reason. The plan is wrong -> correct it with `/irs:implementme T-<n>` in `<repo>-worktrees/T-<n>`. Then `/irs:shipit` there. |
| `owner task` | The item is work that only you can do (for example, create an account). | Do the steps at the end of the run. The last step checks it off in plan.md. |
| `merged in <repo>` | The item was built in another repo, and its PR there is merged. It counts as done. | Nothing, when the line says this wave's PRs check it in plan.md. Else check it in plan.md in a small PR, or wait for a wave that builds an item in your repo. |
| `no clone` | The item is built in another repo, and that repo has no folder next to yours. | Run the clone command in the line. Then `/irs:shipit`. |
| `blocked` | Its `after:` mark names an item that is not in plan.md, or items wait for each other in a circle. | Fix the mark with `/irs:architecture`. |
| `failed` | A command or a session ended with an error (for example a usage limit), or planning wrote no IMPLEMENTME.md. | Repair the cause that the line gives. Then `/irs:shipit` continues at the step that failed. |
| `not checked` | The PR is merged, but plan.md does not show the item as done. | Check the item in plan.md with a small PR. |

When the last item of a chunk is checked off on `main`, the next `/irs:shipit` run writes a chunk report in `.git/shipit/chunk-<N>.md` (`chunk_report.py`). The PR that checks the last item also sets the chunk to `status: done`. The next `/irs:ready` shortens the done chunk in plan.md.

`/irs:ready` shortens a done chunk in plan.md only when that report exists.

## Answer questions while shipit builds

You do not need to wait for a run. At the start, shipit lists what you can do now: the next 2 chunks with no finished plan, and each owner task that waits for nothing. It also opens a terminal with the next session. You run shipit in VS Code, and you installed the small extension of this repo (`python3 ~/.claude/plugins/marketplaces/irskills/vscode/install.py`, one time) -> the terminal of shipit splits, and the session opens beside it. Else the Mac app Terminal opens. A run that [shipit home](home.md#planning-sessions) starts opens no terminal. There you start grill and architecture with a check mark, and ready starts by itself.
1. Answer the questions in that window. Type `/exit` when the session is finished.
2. The next session starts in the same window: grill, then architecture, then ready.
3. After ready, type `/exit`. shipit merges the plan PR. It did not merge -> the window gives the reason: merge the PR on GitHub, then press Enter.
4. The window then starts two things: `/irs:shipit` in a second terminal, and the first session of the next chunk here. You do not wait for the build.

The window looks for work after each session, not only after ready. So after you merge the PRs of one wave, the next `/exit` starts the next wave. It starts no build when:
- a wave already runs: that wave takes the new items;
- each item that can start has an open PR, or waits for your answer;
- 4 item PRs are open;
- `approve-plans` is on: a start approves the plans that wait, so you type `/irs:shipit` yourself;
- you stopped the last run with `wave-stop`, and no chunk became ready after that.

Close the window to stop. The next `/irs:shipit` opens it again. Each line of the list also has the command, to start a session yourself. Run `ahead.py` again at any time to see a new list: `python3 ~/.claude/plugins/marketplaces/irskills/skills/shipit/ahead.py` in your repo folder.

An answer can need something that shipit still builds. Then the item that uses the answer gets a mark, for example `(after: T-12) (rests on T-12: it returns the topic id in the JSON)`. What happens next:
- T-12 merges as planned -> nothing. Your answer is used.
- T-12 merges with a different result -> the planning session of the item sees it in the real code. The item shows `needs you`, and the question says what is true now.
- The PR of T-12 changes while the item is already planned -> shipit plans the item again. It keeps your earlier answers that still fit.
- T-12 is closed or not clean -> the item waits. Nothing builds on your answer.
- T-12 is removed from plan.md -> `/irs:ready` stops, or the item shows `blocked`.

A mark can also name a decision (`rests on D-7`) or another repo (`rests on info-collector D-74`).

> Warning: no script can find a mark that a session forgot. Read the marks in the plan PR. You replace a decision after its chunk is ready -> merge that change soon: the planning session reads only `main`.

Merge an open plan PR before you start a session for the next chunk. The session stops when you forget it.

## Draft and ready PRs
A PR of a build or of a work chat opens as a draft. A draft is not finished, so you do not have to look at it.
- shipit marks the PR ready when its reviews are clean and the checks of GitHub pass for the current commit. A safe change of a work chat has [no review](home.md#which-changes-get-no-review), so only the checks count. A repo with no CI: after the clean review.
- A repo names the GitHub job that runs all its tests, in the list `## Checks` of AGENTS.md: ``- CI test job: `tests` ``. Then a PR gets ready only when that job ran and is green. Another green check is not enough. shipit reads the line from `main`, so a branch cannot change it. Do not name a job that does not run on a draft PR: the PR would stay a draft.
- The same list can name the test command that agents use: ``- Test command: `uv run pytest` ``.
- The checks fail, or are not finished -> the PR stays a draft. [shipit home](home.md#when-a-check-of-a-pr-fails) starts an agent that corrects a failed check. A check that only says that a draft runs no tests (step `Draft PR - tests not run`) does not count. The checks pass later -> the next run of `/irs:shipit`, or [shipit home](home.md), marks it ready. You do nothing. shipit home does this also in a repo that it [only looks at](home.md#a-repo-that-the-app-only-looks-at), and starts no agent there. No check is never a pass in a repo with CI for PRs.
- A draft of shipit cannot become ready by itself -> shipit home shows it under "Tasks" with the reason ([which drafts](home.md#a-draft-that-cannot-become-ready)).
- Before shipit pushes a new commit, the PR becomes a draft again: comment mode, a later change of a work chat, a merge of `main`, a conflict correction, and a correction of a failed check. It becomes ready by the same rule. A correction has no review, so only the checks count.
- A merge of `main` with no other change keeps the review, also when you do it on GitHub. The checks must pass again.
- A merge of `main` or a correction on other code that shipit did not push stays a draft.
- You set a ready PR back to draft -> it stays a draft until shipit does new work on it. A merge of `main` or a correction is not new work.
- Of the runs of one check, a newer run replaces a run that was cancelled or that ended before it. A skipped check counts as passed.
- shipit changes only the PRs that it opened in a build or a work chat, and records each one in `.git/shipit/drafts/`. PRs from before this rule, and from `pr.py`, `/irs:quick`, `/irs:ready` and retro, do not change.
- GitHub refuses a draft PR in your repo (a limit of your plan) -> shipit opens a normal PR and notes it.

## Merge the PRs of a wave

With "up to date before merging" on, merge one PR at a time:
1. Merge one PR.
2. Run `/irs:shipit`: it puts the new `main` into each other open PR of an item. Or click **Update branch** on each PR.
3. Wait for its checks to pass.
4. Merge the next PR. Do steps 2-4 again until all PRs are merged.

shipit does not update a PR when a folder on your Mac uses its branch. Go back to `main` there (`git checkout main`).

You can merge the PRs in any order. Each PR checks off only its own line in plan.md, and shipit keeps both checks when two of them conflict.

Two PRs can change the same lines of another file. The app shipit home corrects such a conflict by itself, also when no run goes ([home.md](home.md#when-a-pr-gets-a-conflict)).

> Warning: the review checked the code before a conflict. After a correction in a code file, read the files that the PR comment names. shipit never merges such a PR by itself. For a large conflict, close the PR and its issue, delete its branch, and start `/irs:shipit` again: it builds the item again.

## Automatic merges

shipit can merge a PR without you when the change is fully proven and not critical. The default is **on**. Off: shipit only writes `shipit would merge it` in the progress file and in a comment on the PR, and you merge.

Turn it off with `/irs:shipit auto-merge off`, and on again with `/irs:shipit auto-merge on`. A run that goes sees the change within about 30 seconds.

A PR merges alone only when all of these are true. One "no", or one unknown answer, and you review it:
1. The last review is clean, after two reviews at most.
2. The reviewer says that you do not need to look, and why. The security review ran, or only text changed.
3. Each result has a proof, and its test fails on the code without the change.
4. The code is exactly the code that the reviewer read.
5. The change is not critical (the list below).
6. The change has a test, and at most 300 changed code lines. A change of text only needs no test. A PR of only text can also merge after a clean text fix (`clean after round 1 (text fix)`). An ADR, AGENTS.md or CLAUDE.md in it still waits for you.
7. All checks on GitHub passed on the newest `main`. Make your test check required (see [Before you start](#before-you-start)): else GitHub can say "ready" before a late check starts.
8. Nobody wrote a comment or a review on the PR.
9. shipit home has no hold on the PR ([a PR on hold](home.md#a-pr-on-hold)). A hold also stops the merge of a plan PR and of a PR of only plan text.
10. The PR is not from a fork. shipit never merges a PR from a fork by itself, also not a plan PR or a PR of only plan text.

Critical changes always wait for you:
- deploy files, GitHub workflows, and scripts (also each new file that can run);
- settings of the tests (for example `conftest.py`, `pytest.ini`);
- secrets and logins;
- database migrations, and code that deletes data;
- permissions and instructions of agents;
- libraries;
- decisions (ADRs, or plan.md text);
- calls that cost money;
- security settings and limits;
- each file that the repo lists in `.github/shipit-critical.txt`.

`.github/shipit-critical.txt` has one path pattern per line, then a space and the reason. Example: `src/worker/claude.py  starts Claude with its permissions`. A pattern that ends with `/` is the full folder. A repo without this file never merges a PR alone.

- See what merged alone: `gh pr list --state merged --label merged-alone`.
- Keep one PR for yourself: put the label `owner-review` on it.
- Take a merge back: use the **Revert** button on the PR page.
- The rules are in `skills/shipit/automerge.py`.

## Plan the waves: `after:` marks

`/irs:architecture` gives each item an `after:` mark and shows you the waves. Confirm them or change them.

| Mark | Meaning |
|---|---|
| `(after: T-10)` | Starts after T-10 is merged. |
| `(after: T-10, T-11)` | Starts after both are merged. |
| `(after: none)` | Can start at once. |
| no mark | Starts after the item above it in plan.md. Old plans with no marks build one item at a time. |

An item needs another item when it calls, reads or changes what that item adds (a function, a table, a field, a file). It also needs it when both change the same function or the same chain of database migrations. When you are not sure, add the mark. A wrong `none` can give two PRs that break `main` together. A mark that is not needed only costs time.

`(repo: <name>)`: the item is built in another repo. shipit builds it in the clone of that repo next to yours (`../<name>`), in the worktree `<name>-worktrees/<your repo>-T-<n>`. The issue and the PR go to that repo. After that PR merges, the item counts as done, and the next PRs in your repo check it in plan.md.

One other mark tells shipit to skip an item:
- `owner task` in the item name: only you can do it.

`/irs:ready` checks the marks. Each mark must name an earlier item that exists, never an item of a later version. Two items with no link between them must not change the same function, table or migration chain.

## Read each IMPLEMENTME.md yourself: `approve-plans on`

By default, your yes in `/irs:ready` approves all items of the chunk. shipit builds each IMPLEMENTME.md that has no open questions, and you do not read it.

To read each file before it is built:
1. Type `/irs:shipit approve-plans on`. The setting stays on for this clone. This builds nothing.
2. Run `/irs:shipit`. Each new item stops after its IMPLEMENTME.md, with the result `approve plan`.
3. Read the file. To change it, open a session in `<repo>-worktrees/T-<n>` and run `/irs:implementme T-<n>`.
4. Run `/irs:shipit`. It builds the items you read.

Type `/irs:shipit approve-plans off` to go back to the default.

This setting does not turn off the reviewer agent. The reviewer agent checks the code of each item in all cases.

## Build one item by hand

You can still build one item at a time, with a stop to read IMPLEMENTME.md:
1. Type `/irs:implementme` (or `/irs:implementme T-<n>`). It writes IMPLEMENTME.md and can ask you questions.
2. Read the file. Ask for changes in the same session.
3. Type `/irs:shipit`. A hook shows the command for a terminal. Run that command. Build mode builds this one item.

## Address your PR comments

1. Leave comments on the PR on GitHub.
2. Run `/irs:shipit <PR#>`.
3. The implementer fixes each comment, answers it, or replies with a proposal when you asked for one. The reviewer checks the fixes. shipit pushes and replies on each thread.
4. You resolve the threads and merge.

## Open and merge a PR in a normal chat
A normal chat (not a run of shipit) can use one script for a PR. Without it, an agent makes a separate call for the push, the PR, each look at the checks, the merge and the update of main.
```bash
python3 skills/shipit/pr.py open "<title>" <text.md>          # push, open the PR, wait for the checks
python3 skills/shipit/pr.py open "<title>" <text.md> --merge  # the same, then merge. Only when you asked for the merge
python3 skills/shipit/pr.py merged                            # you merged it on GitHub: update the local main
```
Run it in the folder of the branch. It stops at the first problem: a failed check, no check, a conflict with main, or changes with no commit. The file `.git/irs-owner-merges` stops each merge. A [hold](home.md#a-pr-on-hold) on the PR also stops `--merge`. The checks can take some minutes.

## Security review

A second agent looks only for security holes in the change. It works at the same time as the first review. It can read files and search in them, and nothing else. Its rules and its list of attacks are from Cloudflare (`vendor/security-audit/`).
- The implementer fixes each finding, also a small one, together with the findings of the first review. The next review checks the fix. The findings are not in the PR. They are in the report, with the ids `S-1`, `S-2`.
- The implementer can dispute a finding that is wrong or that a decision accepts. The next review decides.
- The implementer picks a missing value, for example a limit, and does not ask you. The terminal and the report show it with `(security pick)`.
- A change of only documents, tests or lock files gets no security review.
- It could not run (for example, no Node.js) -> the build continues, the terminal says so, and shipit does not merge the PR alone.
- A run on your PR comments gets one too, for the new changes.

## When a run is not clean

shipit runs at most three reviews. It leaves out the second one when the first one found only text defects and the fix changed only text files. Three reviews do not settle it -> the item stops, and it gets no PR. False text is a finding in round 1. In rounds 2 and 3 it is a finding only when a reader who follows it can do damage. The reviewer does not report style in text at all.

The branch, the folder and the report stay. shipit does not build the item again with the same plan: in the past, a build from zero made new code with new defects. A corrected `IMPLEMENTME.md` with no open question is a new plan: the next run builds it from zero. With the same plan, you have two ways:
- Finish it: open a session in `<repo>-worktrees/T-<n>`. Ask your coding agent to fix the open findings in the report and to open the PR. Read the diff yourself, because no reviewer checked that fix.
- Build it from zero: `git worktree remove --force <repo>-worktrees/T-<n>`, then `/irs:shipit`.

An agent stopped to ask a question -> answer it: `/irs:implementme T-<n>` in `<repo>-worktrees/T-<n>`, then `/irs:shipit` there. That build starts from zero. The commits of the earlier build stay on a branch `old/...`.

The run saves its report in the private repo `shipit-reports`. A build of a work chat of [shipit home](home.md) saves a work report there too. A daily review job (a Claude cloud scheduled task) reads the new reports, and opens a PR in this repo when a skill needs a change. `/irs:retro T-<n>` is optional. Use it when you want to look at one miss yourself.

## Unit tests and integration tests

A unit test checks one function. An integration test starts the app and uses it as a user does, with its real storage.
An end-to-end test uses the whole app, for example in a browser. Only the most important paths get one.

Each item that changes what a user can do gets at least one integration test. The rules are in `rules/parts/test-mix.md`. They follow the [testing trophy](https://kentcdodds.com/blog/the-testing-trophy-and-testing-classifications): write tests, not too many, mostly integration tests.

shipit records how useful each kind is. For each test that fails, the implementer gives one value:

| Value | Meaning |
|---|---|
| `real bug` | The code was wrong. The test was useful. |
| `old test` | The code was right. The test expected the old behavior, or the inside of the code. |
| `test fault` | The test or its setup was wrong from the start. |
| `flaky` | The test failed and passed with no change. |

The first fail of a new test, before its code exists, does not count. For each bug that only a review found, the reviewer gives the kind of test that would show it.

- One item: `### Value of the tests` in its report.
- One chunk: the same heading in the chunk report, as a table.
- The whole repo: run `python3 <skills repo>/skills/shipit/test_value.py` in the repo.

The script compares the two kinds only after 10 failures of each. An agent gives these values, so read some causes yourself before you change the balance.

## Settings

A command with only settings changes them and builds nothing. To build, run `/irs:shipit` with no setting.

| Setting | Turn on | Turn off | Stored in |
|---|---|---|---|
| Read each IMPLEMENTME.md first | `/irs:shipit approve-plans on` | `/irs:shipit approve-plans off` | `.git/irs-approve-plans` (old name: `.git/irs-review`) |
| Merge small, proven PRs without you (on by default) | `/irs:shipit auto-merge on` | `/irs:shipit auto-merge off` | `.git/irs-owner-merges` (the file means off) |
| Learn mode: notes that teach the tech and terms behind each decision (grill, architecture) and each change (IMPLEMENTME.md and PR; not in wave mode with approve-plans off) | `/irs:shipit learn on` | `/irs:shipit learn off` | `.git/irs-learn` |
| The provider: the program that runs the agents and the typed skills. `auto` (the default): shipit chooses it for each session from the usage of each plan | `shipit provider codex` or `shipit provider claude` | `shipit provider auto` | `~/.config/shipit/provider`: one choice for this Mac. See [providers.md](providers.md) |

The files inside `.git` apply only to this clone and are never committed.

### Question tiers: `edge-cases` and `flow`

Two settings say how many questions the planning sessions ask you. The default is `key` in each repo, also a new one.

| Tier | `edge-cases`: unusual situations | `flow`: what a person does, step by step |
|---|---|---|
| `all` | Each edge case | Each step, and the look and feel (layout, controls, labels) |
| `key` (default) | Only likely cases where the answer clearly changes the app | The main path, and each choice that changes what a person can do |
| `core` | Only the always-ask list | Only the main path, start to end |

- Change a tier: `/irs:shipit edge-cases core` or `/irs:shipit flow all`. This builds nothing. You can also add it to a planning session: `/irs:grill chunk 3 flow all`.
- Each tier still asks about security, money (payments in the app, and anything that can give you a bill), data loss, and choices that are expensive to reverse.
- Claude decides each gap below your tier, and still builds and tests it. plan.md marks it `(edge pick)`, `(flow pick)` or `(UI pick)`. The session lists the picks at its end. You can change each one, but you do not have to answer.
- The files are `.git/irs-edge-cases` and `.git/irs-flow`. No file means `key`. Rules: `skills/implementme/tiers.md`.

## Where things are

| What | Where |
|---|---|
| Worktrees of a wave | `<repo>-worktrees/T-<n>/`, next to your repo folder. shipit removes a worktree when its PR is open. A stopped item keeps its worktree. |
| Run record of an item | `.git/shipit/T-<n>/`: the JSON of each agent, `state.json` (the steps that are done), `result.json` (how the build ended), `report.md`, the full check of each result (`proof-check.md`, with its pictures), the output of each session (`wave-implementme.json`, `session-*.json`, `build.log`), and `wave-failure.md` when a session ended without its file. The files of an earlier build are in `run-<k>/`. |
| Chunk report | `.git/shipit/chunk-<N>.md`. |

## Safety

- shipit never pushes to `main`. The agents never merge: only the script can, after the checks in [Automatic merges](#automatic-merges). Each critical or unclear PR waits for you. With automatic merges off, your merge is always the last gate.
- The headless sessions run in Claude Code auto mode: a classifier allows normal work and blocks risky actions. A blocked action can stop that item. The other items continue.
- **An item on an open PR:** shipit builds and reviews at most one item on each PR that waits for you, and nothing on that second item. The second item gets its own PR only after you merge the first one, so you cannot merge them in the wrong order. You change the first PR before its merge -> the second item gets a new review. The change is in the same lines -> shipit plans and builds the second item again, and its old work stays in a branch `old/...`. It takes one of the 4 places.
- At most 4 items run or wait for your merge at the same time. So one run cannot fill your review list or use your usage limit on many half-made items.

- A hook holds two limits (`hooks/agent_guard.py`). An agent that nobody answers cannot run `git push`, and cannot open or merge a PR. A merge command in a quoted text is also blocked, so a search for those words does not run. They cannot skip a git hook (`--no-verify`, `git commit -n`), because your pre-commit hook looks for secrets. They cannot `sleep` longer than 4 minutes in one command: after 5 minutes the context of an agent is not in the cache, and the next call pays for all of it again. The hook reads the text of a command, so it stops mistakes, not every possible command.
- shipit compares the repo before and after each review. A review that changed a tracked file, added a commit or changed the branch gives `not clean`: no push and no PR. A new file that is not in git is named in the report. A session that never edits (each reviewer) runs git with no git hook (`core.hooksPath`). So a hook of your Mac, for example one that runs after a merge, cannot change the repo when a reviewer tries a merge in a temporary folder.
- The PR has the summary, one short real run, `## Before you merge` and `Closes #<issue>`. The full check of each Done-when item is in `proof-check.md` in the run folder, with its pictures. What an agent found outside the task goes to the terminal and the report. A security risk never goes in the PR.

## Cost

Each item uses a new session for IMPLEMENTME.md and one for each agent of the build. A new session does not read the messages of other agents or items, so each model call stays small. The steps between the agents cost no tokens. Each `report.md` has a Cost section with the tokens of each agent. The end of a run gives its total cost.

Each role loads only the tools and instruction files that it needs ([contracts](../README.md#agents-rules-tools-and-limits)). Each agent has a cost limit and a time limit. Waves do this by themselves. Start each typed skill with the launcher, in a terminal, in the app repo:

```
python3 ~/.claude/plugins/marketplaces/irskills/skills/shipit/roles.py grill chunk 3
```

The short form is `irs grill chunk 3` ([how](#start-it-in-a-terminal)). It installs the newest skills, then opens a new Claude Code session that runs `/irs:grill chunk 3`. It also works for `research`, `architecture`, `ready`, `implementme`, `retro` and `quick`. `shipit` starts the same way, but as a script. Use one session per skill: the tools stay the same until the session ends. A hook blocks a typed skill in any other session, and its message gives the command to run. `/clear` and the same skill again is fine.

The model of each step, the cache settings and the measurements behind them are in [token-management.md](token-management.md).

## Problems and fixes

| Problem | Cause | Fix |
|---|---|---|
| "/irs:shipit is a script" | You typed it in Claude Code. | Run the command of the message in a terminal. |
| The wave is empty | No ready chunk on `main`, or each next item waits for an open PR. | Merge the open PRs and the plan PR, or run `/irs:ready` for the next chunk. |
| A PR cannot merge: "branch is out of date" | Another PR of the wave merged first. | Run `/irs:shipit`: it updates the branch. Then wait for the checks. Or click Update branch. |
| A PR waits for a check that never runs | A required check has a different name when its job is skipped. | Make the check name the same in all cases, or remove it from the required checks. |
| `failed` after a clean review | The push or `gh pr create` failed. Items that push at the same time can collide on a git lock file (`.git/config.lock`). | Run `/irs:shipit` again. It pushes and opens the PR, and no agent runs again. |
| "A wave already runs for <owner/repo>" | Another run of this GitHub repo, or a session of it, still goes. It can be in a second clone. | Wait until it ends. The message gives the folder, the start time, and the progress and stop commands. |
| `wave: paused` in `wave.log` | The script could not read GitHub or `main`, or it found an error. After 10 errors of its own in sequence it stops. | It tries again every 30 seconds. The line gives the cause. No answer after 120 seconds: look for a Keychain window that asks for your password. |
| "This is a worktree" | You ran `/irs:shipit` with no IMPLEMENTME.md in a `<repo>-worktrees/T-<n>` folder. | Run it in your repo's main folder. |

## The record of the checks

Before each review, shipit runs the checks of the repo. It can record each run: time, CPU time, memory of the largest process, workers, result, and a content key. Two runs with one key had the same files, command, tools and variables. The record only measures: each check still runs.

- Turn it on in a repo: `echo measure > .git/irs-test-mode`. Turn it off: delete that file. It is off when there is no file.
- See the numbers of the last 7 days: `python3 skills/shipit/testing/report.py 7`.
- The record is `~/.config/shipit/tests/runs.db`, one file for all repos of this Mac. It keeps no output and no variable.
- The record fails -> the check still runs, and its result stays the same.
