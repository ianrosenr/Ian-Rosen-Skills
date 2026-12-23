---
name: shipit
description: "`/irs:shipit` with no IMPLEMENTME.md builds the ready items: each item whose `after:` items are merged, at most 4 at the same time, each in its own worktree and fresh sessions, one PR each. It ends and reports when each PR waits for the user; after the merge, the next `/irs:shipit` starts the next items. With IMPLEMENTME.md it builds that file: issue, implementer, reviewer, at most 3 review rounds, PR, report. `/irs:shipit <PR#>` addresses the user's review comments on that PR with the same loop. The session never merges. wave.py merges a PR that is not critical and fully proven, and a PR of only plan text (plan.md, docs/, README.md, AGENTS.md, CLAUDE.md) with passed checks; `auto-merge off` stops that (default: on). `approve-plans on|off` makes the user approve each IMPLEMENTME.md before its build. `learn on|off` toggles learn mode. `edge-cases all|key|core` and `flow all|key|core` set how many questions the planning sessions ask (default: key). `wave-item [tick T-a,T-b]`: set by wave.py for one item's build. args: \"[PR#] [auto-merge on|off] [approve-plans on|off] [learn on|off] [edge-cases all|key|core] [flow all|key|core] [wave-item [tick T-a,T-b]]\""
model: sonnet
disable-model-invocation: true
metadata:
  version: "1.47.0"
---

# shipit

You orchestrate. Two fresh subagents do the work: one writes the code, one reviews it.

## At a glance
1. Wave mode builds each item that can start, each one in its own session. It reports when each PR waits for the user. After the user merges, the next `/irs:shipit` starts the next items.
2. Build mode builds one item: issue -> implementer -> reviewer -> at most two fixes, each with a review -> PR.
3. Comment mode runs the same loop on the user's PR comments.
4. Clean -> PR. Not clean -> no PR, and the report says why.

| Term | Meaning |
|---|---|
| item, `T-<n>` | One line in plan.md. One item = one PR. |
| wave | All items that can start now. |
| andon | An agent stops and asks, because nobody made a decision that it needs. |
| R | The run dir (below): the full record of one item's run. |
| `base`, `fix_base` | The commit before the build, and the commit before the fix. Reviews diff against them. |
| `tick T-a` | Also check off T-a in plan.md: it was built in another repo and merged there. |
| approve-plans | The user reads and approves each IMPLEMENTME.md before its build. The reviewer agent runs in all cases. |

## Subagents and limits
- Implementer and reviewer are fresh subagents (Agent tool): `subagent_type: irs:implementer` (sonnet) and `irs:reviewer` (opus).
- Type not found -> use general-purpose with `model: sonnet` or `model: opus`, and say so in the report.
- Prompt each: "Read `<this skill's dir>/implementer.md` (or `reviewer.md`) and follow it exactly. Inputs: <paths, mode, round>, out=<R>/<label>.json." The labels are `impl-<k>` and `review-<k>`, with k = 1, 2 or 3. Pass file paths, never pasted content. Add no other instruction: the subagent files hold the rules.
- Each subagent saves its JSON in `out` and replies with one line: its status or verdict, and the file. Never write that JSON yourself. You need its content (PR body, report, an andon) -> `cat` the files once, in the call that needs them.
- Start each one with `run_in_background: false`: the call returns its report. Never wait with `sleep`. A subagent that runs in the background (SendMessage) -> end your turn. Its notification starts you again.
- A reply with no status or verdict, or with no file -> ask the same subagent once to save its JSON (SendMessage). Start the next step only when you have it. Still none -> not clean.
- Never merge. Never push to main. Only scripts merge: wave.py merges an item PR after the checks in `automerge.py`. `plan_pr.py` merges a plan PR (from /irs:ready, wave.py or ahead.py) and each other PR of only plan text (from wave.py).
- Never bypass a push-protection block. Remove the secret and redo the commit.
- A hook says that the reviewer changed the repo -> never work around it. The run is not clean (step 8): name the changed files in the report.

## Run dir (R)
`R = $(git rev-parse --git-common-dir)/shipit/T-<n>`: inside the main .git, never committed.
- It holds each subagent's JSON (`impl-1.json`, `review-1.json`, ...) and `report.md`. Never change a subagent's JSON: /irs:retro reads it.
- Comment mode: `T-<n>` is in the PR title. Run k (1, 2, ...) uses `R/comments-<k>/` as R, `report.md` too, so the build run's files stay.

## Writing (ASD-STE100)
Write every output (chat, reports, files) in ASD-STE100 Simplified Technical English: short sentences of about 20 words, one instruction per sentence, active voice, simple tenses, common words, one word for one meaning. Never change code, paths, frontmatter, quoted user words, or a template's fixed headings and line formats.

## Learn mode
- The Start call prints `learn: on` in build or comment mode, or the args have `learn on|off` -> read `../implementme/learn.md` from this skill's directory. Else never read it.
- Learn mode on -> the build-mode PR body gets a `## Learn` section (step 7). Exception: arg `wave-item` and `approve-plans: off` -> no `## Learn` section.

## Question tiers
Two settings say how many questions grill, architecture, ready and implementme ask. `../implementme/tiers.md` from this skill's directory has the rules. Do not read it for a build.
- Args have `edge-cases all|key|core` or `flow all|key|core` -> write the word: `echo <tier> > "$(git rev-parse --git-common-dir)/irs-edge-cases"` (or `irs-flow`). No other arg -> show both tiers and stop: build nothing. Another arg -> continue with it.
- Each new session uses the new tier. A session that already runs can keep the old one.
- No file -> `key`. Only the user changes a tier.

## Wave mode (`/irs:shipit` with no PR# and no repo-root IMPLEMENTME.md)
A wave = each unchecked item of a ready chunk whose `after:` items are checked on main. `wave.py` builds them. Its docstring has the detail. In short:
- Each item gets its own git worktree `<repo>-worktrees/T-<n>` and two fresh `claude -p` sessions: `/irs:implementme T-<n> wave`, then `/irs:shipit wave-item`.
- The run ends when no session runs and only the user can move the work: each PR waits for the user's review or merge. It waits for a plan made ahead that runs. It waits for GitHub (checks, an update with main, its own merge) at most 20 minutes with no session; then it reports `wave: paused`. After its own merge it starts the next items in the same run. It reads GitHub and `origin/main`, and leaves the main folder alone, so the user can plan the next chunk there.
- Only one wave runs for one GitHub repo, also from a second clone. A second start stops with a message: what runs, where, and how to stop it.
- At most 4 items run or wait for a merge at the same time, from all ready chunks.
- An item builds when its own IMPLEMENTME.md is ready. It is `held` while another item builds or has an open PR on the same file, or on the same `migrations` folder.
- An item whose only open `after:` item has a PR is `planned` while that PR waits. The next `/irs:shipit` after the merge builds it, from main. Its line in plan.md changed on main -> it is planned again.
- At each look, wave.py puts the newest main into each other open PR of an item. It solves a conflict in the checks of plan.md. Each other conflict is for the user.
- For each PR with passed checks, `automerge.py` decides if the user must review it. The line gives each reason. With `auto-merge off` it only says what it would merge.
- `/irs:ready` opens a plan PR (branch `plan-chunk-<N>`) and merges it with `plan_pr.py`. A plan PR that is still open merges in wave.py when each file is plan text and the checks pass. The items of that chunk start after the merge. Each other open PR of only plan text (not an item PR, not a draft) merges the same way.
- An item with `(repo: <name>)` builds in the clone `../<name>`. Its issue, PR and R are there. Its PR merged -> it counts as done, and each build here gets `tick T-<n>`.
- A session that ends without its IMPLEMENTME.md or `report.md` gets `R/wave-failure.md`. wave.py saves it. Do not save it again.
- A `not clean` item needs no `/irs:retro`: a daily job reads each report and improves the skills. Its branch and worktree stay. wave.py never builds it again by itself, because a build from zero makes new code with new defects.

Steps:
1. Approve-plans flag: `$(git rev-parse --git-common-dir)/irs-approve-plans`. The old file name `irs-review` also counts as on.
   - Arg `approve-plans on` -> create it; `approve-plans off` -> delete it and `irs-review`.
   - Flag on -> wave.py stops each new item after its IMPLEMENTME.md; the next run builds it.
   - Flag off (default) -> the user approved the items at `/irs:ready`, so each IMPLEMENTME.md with no Questions builds at once.
   Auto-merge is on, unless the file `$(git rev-parse --git-common-dir)/irs-owner-merges` exists. Arg `auto-merge off` -> create it; `auto-merge on` -> delete it. Only the user changes it: never delete it for another reason. An arg that only changes a flag, while a run goes -> change the flag, say so, and stop: the run reads it at each look.
2. Run `python3 <this skill's dir>/wave.py` with Bash `run_in_background` (it ends when each PR waits for the user). Then tell the user in one line each:
   - "shipit reports here when each PR waits for you. Then merge, and run `/clear` and `/irs:shipit` for the next items."
   - the progress command `tail -f <common git dir>/shipit/wave.log`, and the stop command `touch <common git dir>/shipit/wave-stop`.

   Then run `python3 <this skill's dir>/ahead.py --open` and show its output word for word. It lists what the user can answer while the items build, and opens a terminal window with the next session. When a session there ends, that window starts `/irs:shipit` in a second terminal, if an item can build and no wave runs. Add: "You do not need to wait for this run."

   Do not poll; wait for the notification that the run ended. Read its JSON output.
3. Handle two keys first:
   - `stop` -> show the message; nothing ran.
   - `chunk_reports_needed` -> for each chunk N, write `$(git rev-parse --git-common-dir)/shipit/chunk-<N>.md` from `chunk-report-template.md` in this skill's directory. Data:
     - each item's `R/report.md`;
     - each item's `sessions` in the wave.py output or its `R/wave-implementme.json` and `R/wave-shipit.json` (`total_cost_usd`);
     - the plan PR: `gh pr list --state all --head plan-chunk-<N> --json number,url,createdAt,mergedAt,files` (none: `--search "carries the plan of chunk <N>"`, the way before 1.36.0);
     - plan.md.
4. Reply, in this order:
   - the learn mode line;
   - the total cost of the wave's headless sessions (sum of each item's `sessions` usd);
   - the approve-plans line (`approve-plans: on` or `approve-plans: off (turn on: approve-plans on)`);
   - the question tiers line (`question tiers: edge-cases <tier>, flow <tier>`), from the Start call;
   - each PR that shipit merged, or would merge, without the user;
   - one line per item: `T-<n>: <state>: <detail>`;
   - each chunk report path;
   - Next: the text for each state in the table below.

| State | Next |
|---|---|
| PR, CI failed or PR, CI not done | "Open the check's link. Re-run a failed check (`gh run rerun <run id> --failed`). It passes -> the test is flaky: treat the item as a PR, and fix the test in its own PR. It fails again -> name the failure in a PR review comment, then `/clear` and `/irs:shipit <PR#>`." |
| PR, no CI | "The repo has no CI, so no test checks this change. Read the diff yourself, then merge." |
| PRs | "Review and merge them in any order. Then `/clear` and `/irs:shipit`: it updates each other open PR and starts the next items." |
| PR, conflict | "Open a session in the main folder. Ask Claude to merge main into the branch that the line names, and read the result: no reviewer checks it." |
| planned | "Merge the PR that the line names. Then `/clear` and `/irs:shipit` builds it." |
| merged | Nothing to do. |
| plan PR | "shipit did not merge it, for the reason in the line. Repair that, or review and merge the PR yourself. Then `/clear` and `/irs:shipit`." |
| plan merged | Nothing to do. The items of the chunk start. |
| plan PR, checks run | Nothing. shipit merges it when its checks pass. |
| docs merged | Nothing to do. |
| docs PR | "shipit did not merge this PR of only plan text, for the reason in the line. Repair that, or review and merge it yourself." |
| no plan PR | "Run the command in the line. shipit merges the PR." |
| old plan branch | "Nothing. You need nothing from the branch -> run the command in the line." |
| needs you | "Open a session in the folder the line names and run the `/irs:implementme` command the line gives (an item of another repo needs its `plan=` arg): it asks you its questions and updates the draft. Then `/irs:shipit` in the main folder, in a new session. A run that still goes builds it by itself." |
| not clean or no PR | Give the next step from the line. A `no PR` line gives none -> use "Not clean" in Report. |
| failed | "The session ended with an error. Do the step of the line. It gives none -> `/clear` and `/irs:shipit` try it again." |
| held or waiting | "Merge the PR that blocks it. Then `/clear` and `/irs:shipit`." |
| paused | "shipit waited 20 minutes for GitHub. Look at the reason in the line (network, a password window). Then `/clear` and `/irs:shipit`: it continues." |
| approve plan | "Read the file; ask for edits in `/irs:implementme T-<n>` in that folder. The next start of `/irs:shipit` builds it. A run still goes -> stop it first (`wave-stop`), or wait for its end." |
| PR open | "Review and merge it." |
| not checked | "The PR is merged, but plan.md does not show it. Check the item in plan.md with a small PR before the next `/irs:shipit`." |
| blocked | "Correct the `after:` mark that the line names with `/irs:architecture`." |
| owner task | "Only you can do it. Do it, then check it in plan.md." |
| PR closed | "You closed the PR without a merge. `/irs:shipit` builds the item again from zero. You do not want it -> remove the item from plan.md." |
| no clone | "Run the clone command in the line. Then `/clear` and `/irs:shipit`." |
| `merged in <repo>` | The wave's PRs check it -> nothing to do; else "Check it in plan.md in a small PR, or wait for a wave that builds an item here." |
| Empty wave and no PR open | Say what is next, as `/irs:implementme` precondition 3 does. |

## Start (all modes: your first tool call)
Run exactly this one Bash call. It always exits 0, so it never shows an error. Never test a file with `ls`: a missing file exits 1.
```
c=$(git rev-parse --git-common-dir); f=IMPLEMENTME.md; echo "implementme: $([ -f $f ] && echo yes || echo no)"; echo "branch: $(git branch --show-current)"; echo "approve-plans: $([ -e "$c/irs-approve-plans" ] || [ -f "$c/irs-review" ] && echo on || echo off)"; echo "learn: $([ -e "$c/irs-learn" ] && echo on || echo off)"; for s in edge-cases flow; do v=$(cat "$c/irs-$s" 2>/dev/null); case "$v" in all|core) ;; *) v=key;; esac; echo "$s: $v"; done; echo "gh: $(gh auth status >/dev/null 2>&1 && echo ok || echo 'not logged in')"; [ -f $f ] && { sed -n '1,4p' $f; grep -m1 '^> ' $f; sed -n '/^## Questions/,/^## /p' $f; }; true
```
With an IMPLEMENTME.md it also prints the file's first lines (title, `test_cmd`, `issue:`, `plan:`), the plan.md line and the Questions section. That is all you need from the file. Never `cat` IMPLEMENTME.md: the subagents read it, and each of your later calls would read it again.

Mode:
- args have a PR# -> comment mode.
- Else `implementme: yes` -> build mode.
- Else wave mode.

## Few calls
Each model call reads the whole conversation again. Do each stage in one Bash call, never one call per command.
- Stages: build steps 1-3; step 7; the report data (`cost.py`, `git diff --numstat`, the report copies). Comment mode: steps 1-3; step 5.
- Chain the commands with `&&`, so a failed step stops the stage. Print one short line per step (`gh issue create ... | tail -1`, `git rev-parse HEAD`).
- Write a file (the PR body) with a quoted heredoc in the same call as the commands that use it.
- Send tool calls that do not depend on each other in one reply.

## Build mode (`/irs:shipit` with IMPLEMENTME.md)
1. Preconditions, from the Start call's output. Stop on the first one that fails:
   - `branch:` is a `t-*` branch;
   - `implementme: yes`;
   - the Questions section says none (else stop: answer them first);
   - `gh: ok`.

   Then record the start time (`date -u +%FT%TZ`) and copy IMPLEMENTME.md to R (cost.py reads it).
2. Issue:
   - `issue:` line is none -> `gh issue create --title "T-<n>: <title>" --body-file IMPLEMENTME.md`; write the number into the `issue:` line in the same Bash call. Use Python, not `sed -i` (its flags differ on macOS and Linux):
     ```
     I=$(gh issue create ... | grep -o '[0-9]*$') && python3 -c 'import re,sys;p="IMPLEMENTME.md";t=open(p).read();open(p,"w").write(re.sub(r"(?m)^issue: .*$","issue: #"+sys.argv[1],t,count=1))' "$I"
     ```
   - `issue: #I` already set (re-run) -> stop if tracked files other than IMPLEMENTME.md have uncommitted changes. Keep the old commits: `git branch -f old/t-<n>-$(git rev-parse --short HEAD)`, and name that branch in the report. Then copy IMPLEMENTME.md to R, `git reset --hard <start>`, restore the copy, `gh issue edit I --body-file IMPLEMENTME.md`. `<start>` = `git merge-base origin/main HEAD`.
3. Record `base = git rev-parse HEAD`. Implementer, mode `build`.
4. Reviewer, round 1 (base, IMPLEMENTME.md, R as an absolute path).
5. Findings:
   1. Record `fix_base = git rev-parse HEAD`.
   2. Implementer, mode `fix` (findings file: `R/review-1.json`).
   3. Step 6 decides if a review follows.

   Andon from either -> skip to 8.
6. After the fix, decide the next review. Run this in the same call that reads the implementer's result. It prints each changed file that is not plain text:
   ```
   git diff --name-only <fix_base>..HEAD | awk '/^docs\/adr\//{print;next} /(^|\/)README\.md$|^CHANGELOG\.md$|^docs\/.*\.(md|html|svg|d2)$/{next} {print}'
   ```
   - The fix changed at least one file, the command prints nothing, the implementer disputed no finding, and `review-1.json` has no finding in code, tests, config or text that the app shows -> no round 2. The run is clean: `clean after round 1 (text fix)`. Use the `proof` of `review-1.json`.
   - Else reviewer, round 2 (prior findings + implementer result + fix_base + R). Round 2 has findings -> one more fix and one more review: do step 5 again with a new `fix_base`, `R/review-2.json`, `impl-3` and round 3.
   - Stop after round 3 whatever it says. Never a fourth round. Verdict `clean` with `wording` entries is clean: do not fix them, list them (step 7).
7. Clean. Do these in order:
   - **Remove IMPLEMENTME.md:** `git rm IMPLEMENTME.md` if it is tracked, else `rm IMPLEMENTME.md`.
   - **Update plan.md** (IMPLEMENTME.md has no `plan:` line):
     - Check `- [x] T-<n>` and each item of the `tick` arg.
     - Then each `status: ready` chunk whose `T-<n>` items are all checked (owner tasks too; session lines do not count) gets `status: done`.
     - Change no other plan.md line: other items' PRs change it at the same time. Two PRs that make the same edit merge with no conflict.
   - **Or leave the plan alone** (a `plan: <owner/repo>` line -> plan.md is in that repo):
     - Edit no plan file here (this repo can have its own `PLAN.md`, and macOS file names ignore case).
     - The PR body and report say "plan.md is in <owner/repo>. The next /irs:shipit wave there checks T-<n>." Copy that sentence word for word: wave.py finds the PR by it.
   - **Commit** `T-<n>: done`. Nothing to commit (`git status --porcelain` is empty) -> skip the commit.
   - **Push and open the PR:** `gh pr create --title "T-<n>: <title>"`. Body:
     - `Closes #I`;
     - what changed, tests, the review summary (below);
     - the PR changes code -> `## Proof` (see "Proof section");
     - an implementer JSON has `notes` -> `## Found outside this task`: each note in one line, with its `file:line`. Open no issue: the owner decides. A security risk -> only in the chat reply and the report, never in the PR (the repo can be public);
     - the clean review has `wording` -> `## Open wording`: each entry in one line, with its `file:line`;
     - learn mode on -> then `## Learn`: write it from `git diff <base>...HEAD`, with `file:line` in each note. Do not copy IMPLEMENTME's `## Learn`; describe the code as built.
   - **Wait for the PR's CI checks:** `python3 <this skill's dir>/checks.py <n>` (Bash timeout 600000). It prints one line: `checks: pass`, `checks: failed: <name> <link>`, `checks: not done after 570 s` or `checks: none (repo has no CI)`. Put that line in the chat reply and the report. Do not try to fix a failed check in this run.
8. Not clean (round 3 findings or an andon): no PR, no push. Branch and IMPLEMENTME.md stay.

## Proof section (`## Proof` in the body of each PR that changes code)
It shows the owner that the reviewer used the change and that it works. Write it from `proof` in the JSON of the clean review.
- The PR changes only documentation (text for people: READMEs, `docs/`, ADRs, plan.md, code comments; config, CI, deploy and test files count as code) -> write no `## Proof` section, and do not ask the reviewer for proof.
- Give the owner no steps to do. The section reports what the reviewer did, never what the owner must do.
- One entry per Done-when item that changes code: the item's text, the kind (`run`, `test` or `none`), `did` (what the reviewer did and saw), the screenshot, then the command and its output in a code block.
- Put the strongest proof first: entries with a screenshot, then `run`, then `test`, then `none`.
- Kind `test` -> write "Only a test: <why>". It is the weakest proof.
- Copy `did`, the command and the output word for word, with a script that reads the JSON file. Never write, shorten or correct an output yourself.
- An entry has a `screenshot` -> write the PR body to `R/pr-body.md`, put `![<the item's text>](./proof-<n>.png)` in the entry, and add `--attach R/proof-<n>.png` to the `gh pr create` or `gh pr edit` command. `gh` uploads the image and corrects the link. The upload fails -> keep the text proof, and write "Screenshot not uploaded". Then delete the local images in both cases (`rm -f R/proof-*.png`): the PR description is the only place for them.
- Kind `none` -> write "Not proven: <why>". Never hide it.
- An output holds a secret or personal data -> replace that value with `<removed>` before you push.
- The clean review has no `proof`, or an item that changes code is missing -> ask the reviewer once for it (SendMessage). Still missing -> write "Not proven: the reviewer gave no proof".

## Comment mode (`/irs:shipit <PR#>`)
1. `gh pr checkout <PR#>`; `git pull`. Record the start time. Issue I = the `Closes #I` in the PR body. `gh issue view I --json body` -> `R/issue.md` (the original IMPLEMENTME).
2. Unresolved review threads (`gh api graphql`, pullRequest.reviewThreads where isResolved false: thread id, path, line, comment bodies) + the latest review's summary body -> `R/comments.json`.
3. `base = HEAD`. Implementer, mode `comments` (issue.md + comments file). Pass only these files and `out`. Never say how to solve a comment: issue.md can hold an owner decision about it.
4. Reviews as in build steps 4-6, plus it checks every comment was addressed.
5. Clean -> push; reply on each thread with the implementer's reply + commit sha (`addPullRequestReviewThreadReply`). Never resolve threads; the user does.
   Then replace the `## Proof` section of the PR body with the new proof (`gh pr edit <PR#> --body-file R/pr-body.md`), or add it if there is none. The PR changes only documentation -> skip this step. Read the current body first, and change no other text in it.
6. Not clean -> no push, no replies.

## Report (build and comment mode)
Chat reply with the arg `wave-item`: nobody reads it. wave.py keeps only its last 400 characters, for an item with no PR. Reply only:
- `report: <path of R/report.md>`;
- the PR link and its checks line, or `no PR: <the reason in one sentence>. <the "Next:" text below>` (this last line: 350 characters max).

Chat reply in each other case (the owner reads it), terse bullets:
- The learn mode line.
- Built: what changed (files), tests added.
- Review 1: each finding (id, one line) and how it was fixed. Clean -> "clean".
- Review 2 and 3: clean, or each outstanding finding (id, one line). Not run -> say so.
- Open wording: each `wording` entry (id, one line), or leave the bullet out.
- Disputes and andons (question + options).
- Found outside this task: each implementer `notes` line, or leave the bullet out.
- Comment mode: per comment: changed | answered | disputed, one line.
- PR link and its checks line, or "no PR".
- The next step:
  - Not clean, round 3 findings: "Next: the branch and the folder stay. Ask Claude in <folder> to fix the open findings and to open the PR, then read the diff yourself: no reviewer checked that fix. Optional: `/irs:retro T-<n>`."
  - Not clean, andon: "Next: `/irs:implementme T-<n>` in <folder> to answer the question. Then `/irs:shipit` there, in a new session."
  - Checks failed: "Next: open the failed check's link. Re-run it (`gh run rerun <run id> --failed`). It passes -> the test is flaky: merge, and fix the test in its own PR. It fails again -> name the failure in a PR review comment, then `/clear` and `/irs:shipit <PR#>`."
  - Checks none: "No test checks this change: read the diff yourself before you merge." Then the clean line.
  - Clean, build mode: "Next: review PR #n on GitHub. Comments -> `/clear`, then `/irs:shipit <n>`. Merged -> `/clear`, then `/irs:shipit` for the next items."

`R/report.md`: follow `report-template.md` in this skill's directory. The daily report review is its only reader. Keep its headings and their order; write "none" in an empty section. Write it in one Bash call: a quoted heredoc for your text, and commands for the parts that a command gives (the Cost tables, the plan.md line). Never type a command's output again.
- Repo name (Facts, report file names): `gh repo view --json name -q .name`, never the folder name. A wave item runs in `<repo>-worktrees/T-<n>`.
- Cost: `python3 <this skill's dir>/cost.py R/IMPLEMENTME.md R impl-1=<transcript> review-1=<transcript> ... > R/cost.txt` (comment mode: `R/issue.md`). Each transcript is the `output_file` of that subagent's task notification. No `output_file` -> give the agent id from the Agent result (`impl-1=<agentId>`); cost.py finds the transcript. The Cost section gets the file up to its last table: `sed '/^All context items/,$d' R/cost.txt`. The full file stays in R.
- Fluff judgement: read only the "Fluff candidates" table (`sed -n '/^Fluff candidates/,/^Start prompt parts/p' R/cost.txt`). Judge at most 3 candidates, each above 5% of its agent's cache read: keep (why) or cut (skill change). Never open a transcript for it.
- Change size: `git diff --numstat <base>...HEAD`, summed into src, tests and other.
- Finding type: bug, missing test, security, naming, docs or out of scope. An open `wording` entry is a row with type `docs` and fix `open (wording)`.
- Put the cost tables only in `R/report.md`, not in chat or the PR body.
- Save the report: `~/Projects/shipit-reports/add-report.sh R/report.md <YYYY-MM-DD>-<repo>-T-<n>`, if that script exists. Never copy a report there by hand. It refuses a bad format once: correct the report, then run it again. A chunk report (wave mode): the same script, with the name `<YYYY-MM-DD>-<repo>-chunk-<N>`.
