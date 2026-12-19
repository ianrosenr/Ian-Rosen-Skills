---
name: shipit
description: "`/irs:shipit` with no IMPLEMENTME.md runs a wave: every ready item whose `after:` items are merged, each in its own worktree and fresh sessions, one PR each. With IMPLEMENTME.md it builds that file: issue, implementer, reviewer, at most 2 review rounds, PR, report. `/irs:shipit <PR#>` addresses the user's review comments on that PR with the same loop. Never merges. `approve-plans on|off` makes the user approve each IMPLEMENTME.md before its build. `learn on|off` toggles learn mode. `wave-item [tick T-a,T-b]`: set by wave.py for one item's build. args: \"[PR#] [approve-plans on|off] [learn on|off] [wave-item [tick T-a,T-b]]\""
model: sonnet
disable-model-invocation: true
metadata:
  version: "1.31.0"
---

# shipit

You orchestrate. Two fresh subagents do the work: one writes the code, one reviews it. You never merge.

## At a glance
1. Wave mode finds every item that can start now and builds each one in its own session.
2. Build mode builds one item: issue -> implementer -> reviewer -> at most one fix and a second review -> PR.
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
- Implementer and reviewer are fresh subagents (Agent tool): `subagent_type: irs:implementer` (sonnet) and `irs:reviewer` (opus). They have only file and shell tools, and they do not load CLAUDE.md or AGENTS.md (`omitClaudeMd`). Their instructions file and IMPLEMENTME.md hold what they need.
- Type not found -> use general-purpose with `model: sonnet` or `model: opus`, and say so in the report.
- Prompt each: "Read `<this skill's dir>/implementer.md` (or `reviewer.md`) and follow it exactly. Inputs: <paths, mode, round>."
- Start each one with `run_in_background: false`. The call then returns its report when it ends.
- Never wait with `sleep`. A subagent runs in the background (SendMessage) -> end your turn. Its notification starts you again.
- Pass file paths, never pasted content.
- Tell each subagent: "`## Learn` in IMPLEMENTME.md is for the owner; ignore it."
- Add no other instructions: the subagent files hold the rules.
- A report with no valid JSON -> ask the same subagent once for the full JSON (SendMessage). Start the next step only when you have it. Still not valid -> not clean.
- Never merge. Never push to main.
- Never bypass a push-protection block. Remove the secret and redo the commit.
- A hook says that the reviewer changed the repo -> never work around it. The run is not clean (step 8): name the changed files in the report.

## Run dir (R)
`R = $(git rev-parse --git-common-dir)/shipit/T-<n>`
- It is inside the main .git and never committed. (A worktree's own git dir is deleted with the worktree.)
- Save every subagent's JSON there word for word (`impl-1.json`, `review-1.json`, ...) plus `report.md`.
- Never shorten, rewrite or summarize it. /irs:retro reads it.
- Comment mode: `T-<n>` is in the PR title. Run k (1, 2, ...) keeps all its files, `report.md` too, in `R/comments-<k>/`. Use that folder as R, so the build run's files stay.

## Writing (ASD-STE100)
Write every output in ASD-STE100 Simplified Technical English: chat, reports and every file you write. Use short sentences: 20 words max for an instruction, 25 for a description. Write one instruction per sentence, in the active voice and simple tenses. Use one word for one meaning and simple, common words. Do not use idioms or filler. Do not change code, paths, frontmatter, quoted user words, or a template's required headings and line formats.

## Learn mode
- Read `../implementme/learn.md` from this skill's directory only when the Start call prints `learn: on` in build or comment mode, or the args have `learn on|off`.
- Handle the `learn on|off` arg as it says.
- Learn mode on -> the build-mode PR body gets a `## Learn` section (step 7).
- Exception: arg `wave-item` and the Start call prints `approve-plans: off` -> no `## Learn` section (owner choice: learning matters most in grill and architecture).

## Wave mode (`/irs:shipit` with no PR# and no repo-root IMPLEMENTME.md)
A wave = each unchecked item of a ready chunk whose `after:` items are checked on main. wave.py builds them at the same time.

The plan rides in the first item PR:
- `/irs:ready` commits a chunk's plan to a local branch `plan-chunk-<N>`, with no PR.
- While main's plan.md does not show that chunk `ready` or `done`, wave.py rebases the branch on main and reads plan.md from it.
- It builds only the wave's first item of this repo, from that branch. Each other item is `held`. Why: two PRs that each add the plan and check a different item conflict in plan.md.
- Every item of the wave builds in another repo -> all of them build, and the plan waits in the local branch. The next item of this repo carries it. Those sessions read plan.md from the worktree `<repo>-worktrees/plan-chunk-<N>`.
- No item that is left builds in this repo -> wave.py stops and asks for a plan PR.
- Once main has the plan, wave.py deletes the branch and that worktree.

How each item builds:
- Each item gets its own git worktree in `<repo>-worktrees/T-<n>` next to the repo.
- In it, a fresh `claude -p` session runs `/irs:implementme T-<n> wave`, then a second one runs `/irs:shipit`. Fresh sessions keep each item's context small. `roles.py` in this skill's directory sets the tools and instruction files of each one.

An item with `(repo: <name>)`:
- It builds in the clone `../<name>` next to this repo, in the worktree `<name>-worktrees/<this repo>-T-<n>`.
- Its issue, PR and R are in that repo.
- Its PR merged -> it counts as done, and wave.py gives each build here `tick T-<n>`.

A session that ends without its IMPLEMENTME.md or `report.md`: wave.py writes `R/wave-failure.md` and saves it with `~/Projects/shipit-reports/add-report.sh`, if that script exists. Do not save it again.

A not-clean item needs no `/irs:retro`:
- The owner has a daily review job. It reads each report in `shipit-reports` and opens a PR that improves the skills.
- A wave builds a `not clean` item again when the plugin commit differs from the one in its `report.md`.
- It does not build the item again when the worktree has work that is newer than the report, or the result is an andon.

Steps:
1. Approve-plans flag: `$(git rev-parse --git-common-dir)/irs-approve-plans`. The old file name `irs-review` also counts as on.
   - Arg `approve-plans on` -> create it; `approve-plans off` -> delete it and `irs-review`.
   - Flag on -> wave.py stops each new item after its IMPLEMENTME.md; the next run builds it.
   - Flag off (default) -> the user approved the items at `/irs:ready`, so each IMPLEMENTME.md with no Questions builds at once.
2. Run `python3 <this skill's dir>/wave.py` with Bash `run_in_background` (a wave can take an hour). Do not poll; wait for the notification. Read its JSON output.
3. Handle two keys first:
   - `stop` -> show the message; nothing ran.
   - `chunk_reports_needed` -> for each chunk N, write `$(git rev-parse --git-common-dir)/shipit/chunk-<N>.md` from `chunk-report-template.md` in this skill's directory. Data:
     - each item's `R/report.md`;
     - each item's `sessions` in the wave.py output or its `R/wave-implementme.json` and `R/wave-shipit.json` (`total_cost_usd`);
     - the item PR that carried the plan: `gh pr list --state all --search "carries the plan of chunk <N>" --json number,url,createdAt,mergedAt,files` (an old repo: `--head plan-chunk-<N>`);
     - plan.md.
4. Reply, in this order:
   - the learn mode line;
   - the total cost of the wave's headless sessions (sum of each item's `sessions` usd);
   - the approve-plans line (`approve-plans: on` or `approve-plans: off (turn on: approve-plans on)`);
   - one line per item: `T-<n>: <state>: <detail>`;
   - each chunk report path;
   - Next: the text for each state in the table below.

| State | Next |
|---|---|
| PR, CI failed or PR, CI not done | "Open the check's link. Re-run a failed check (`gh run rerun <run id> --failed`). It passes -> the test is flaky: treat the item as a PR, and fix the test in its own PR. It fails again -> name the failure in a PR review comment, then `/clear` and `/irs:shipit <PR#>`." |
| PR, no CI | "The repo has no CI, so no test checks this change. Read the diff yourself, then merge. Then `/clear` and `/irs:shipit` for the next wave." |
| PRs | "Review and merge them in any order. After a merge, click Update branch on each other PR of the wave and wait for its checks. Then `/clear` and `/irs:shipit` for the next wave." |
| needs you | "Open a session in the folder the line names and run the `/irs:implementme` command the line gives (an item of another repo needs its `plan=` arg): it asks you its questions and updates the draft. Then `/clear` and `/irs:shipit` in the main folder." |
| not clean or no PR | Give the next step from the line. A `no PR` line gives none -> use "Not clean" in Report. |
| failed | "The planning session wrote no IMPLEMENTME.md. `/clear` and `/irs:shipit` try it again." |
| held | "It runs in the next wave." |
| approve plan | "Read the file; ask for edits in `/irs:implementme T-<n>` in that folder; then `/clear` and `/irs:shipit`." |
| no clone | "Run the clone command in the line. Then `/clear` and `/irs:shipit`." |
| `merged in <repo>` | The wave's PRs check it -> nothing to do; else "Check it in plan.md in a small PR, or wait for a wave that builds an item here." |
| Empty wave and no PR open | Say what is next, as `/irs:implementme` precondition 3 does. |

## Fresh session (all modes, before any tool call)
`/irs:shipit` must start the conversation. Your context has an earlier user request, tool call, tool result, or a summary of them -> stop. Make no tool call. Reply: "Run `/clear`, then type `/irs:shipit` again. Each model call reads the whole conversation again, so a fresh session costs less." Session-start text (CLAUDE.md, memory, system notes) does not count.

## Start (all modes: your first tool call)
Run exactly this one Bash call. It always exits 0, so it never shows an error. Never test a file with `ls`: a missing file exits 1.
```
c=$(git rev-parse --git-common-dir); echo "implementme: $([ -f IMPLEMENTME.md ] && echo yes || echo no)"; echo "branch: $(git branch --show-current)"; echo "approve-plans: $([ -e "$c/irs-approve-plans" ] || [ -e "$c/irs-review" ] && echo on || echo off)"; echo "learn: $([ -e "$c/irs-learn" ] && echo on || echo off)"
```
Mode:
- args have a PR# -> comment mode.
- Else `implementme: yes` -> build mode.
- Else wave mode.

## Few calls
Each model call reads the whole conversation again. Do each stage in one Bash call, never one call per command.
- Stages: build steps 1-3; step 7; the report data (`cost.py`, `git diff --numstat`, the report copies). Comment mode: steps 1-3; step 5.
- Chain the commands with `&&`, so a failed step stops the stage and prints its error. Print one short line per step (for example `gh issue create ... | tail -1`, `git rev-parse HEAD`).
- Write a file (a subagent's JSON, the PR body) with a quoted heredoc in the same call as the commands that use it.
- Send tool calls that do not depend on each other in one reply: save `impl-1.json` and start the reviewer together.

## Build mode (`/irs:shipit` with IMPLEMENTME.md)
1. Preconditions:
   - on a `t-*` branch;
   - repo-root IMPLEMENTME.md exists;
   - its Questions section says none (else stop: answer them first);
   - `gh auth status` ok.

   Then record the start time (`date -u +%FT%TZ`) and copy IMPLEMENTME.md to R (cost.py reads it).
2. Issue:
   - `issue:` line is none -> `gh issue create --title "T-<n>: <title>" --body-file IMPLEMENTME.md`; write the number into the `issue:` line in the same Bash call. Use Python, not `sed -i` (its flags differ on macOS and Linux):
     ```
     I=$(gh issue create ... | grep -o '[0-9]*$') && python3 -c 'import re,sys;p="IMPLEMENTME.md";t=open(p).read();open(p,"w").write(re.sub(r"(?m)^issue: .*$","issue: #"+sys.argv[1],t,count=1))' "$I"
     ```
   - `issue: #I` already set (re-run) -> stop if tracked files other than IMPLEMENTME.md have uncommitted changes. Keep the old commits: `git branch -f old/t-<n>-$(git rev-parse --short HEAD)`, and name that branch in the report. Then copy IMPLEMENTME.md to R, `git reset --hard <start>`, restore the copy, `gh issue edit I --body-file IMPLEMENTME.md`. `<start>` = the newest `Plan: chunk <N> ready` commit on the branch (`git log --format=%H --grep '^Plan: chunk' -1 main..HEAD`), else `main`.
3. Record `base = git rev-parse HEAD`. Implementer, mode `build`.
4. Reviewer, round 1 (base, IMPLEMENTME.md, R as an absolute path).
5. Findings:
   1. Record `fix_base = git rev-parse HEAD`.
   2. Implementer, mode `fix` (findings file).
   3. Reviewer, round 2 (prior findings + implementer result + fix_base + R).

   Andon from either -> skip to 8.
6. Stop after round 2 whatever it says. Never a third round. Verdict `clean` with `wording` entries is clean: do not fix them, list them (step 7). Round 1 has findings and `wording` -> the findings file holds only the findings.
7. Clean (round 1 or 2 clean). Do these in order:
   - **Remove IMPLEMENTME.md:** `git rm IMPLEMENTME.md` if it is tracked, else `rm IMPLEMENTME.md`.
   - **Update plan.md** (IMPLEMENTME.md has no `plan:` line):
     - Check `- [x] T-<n>` and each item of the `tick` arg.
     - Then each `status: ready` chunk whose `T-<n>` items are all checked (owner tasks too; session lines do not count) gets `status: done`.
     - Change no other plan.md line: other items' PRs change it at the same time. Two PRs that make the same edit merge with no conflict.
     - (Wave mode writes the chunk report; `/irs:ready` shortens a done chunk.)
   - **Or leave the plan alone** (a `plan: <owner/repo>` line -> plan.md is in that repo):
     - Edit no plan file here (this repo can have its own `PLAN.md`, and macOS file names ignore case).
     - The PR body and report say "plan.md is in <owner/repo>. The next /irs:shipit wave there checks T-<n>." Copy that sentence word for word: wave.py finds the PR by it.
   - **Commit** `T-<n>: done`. Nothing to commit (`git status --porcelain` is empty) -> skip the commit.
   - **Push and open the PR:** `gh pr create --title "T-<n>: <title>"`. Body:
     - `Closes #I` (merging closes the issue; GitHub deletes the branch when the repo has auto-delete on);
     - the branch has a commit `Plan: chunk <N> ready` (`git log --format=%s main..HEAD`) -> the line "This PR carries the plan of chunk <N>: review plan.md and the ADRs first." Copy it word for word: the chunk report finds the PR by it;
     - what changed, tests, the review summary (below);
     - the PR changes code -> `## Proof` (see "Proof section");
     - an implementer JSON has `notes` -> `## Found outside this task`: each note in one line, with its `file:line`. Open no issue: the owner decides. A security risk -> only in the chat reply and the report, never in the PR (the repo can be public);
     - the clean review has `wording` -> `## Open wording`: each entry in one line, with its `file:line`;
     - learn mode on -> then `## Learn`: write it from `git diff <base>...HEAD`, with `file:line` in each note. Do not copy IMPLEMENTME's `## Learn`; describe the code as built.
   - **Wait for the PR's CI checks:** `python3 <this skill's dir>/checks.py <n>` (Bash timeout 600000). It prints one line:
     - `checks: pass`
     - `checks: failed: <name> <link>`
     - `checks: not done after 570 s`
     - `checks: none (repo has no CI)` (no `.github/workflows` file: it does not wait)

     Put that line in the chat reply and the report. Do not try to fix a failed check in this run.
8. Not clean (round 2 findings or an andon): no PR, no push. Branch and IMPLEMENTME.md stay.

## Proof section (`## Proof` in the body of each PR that changes code)
It shows the owner that the PR does what it says. Write it from `proof` in the JSON of the clean review.
- The PR changes only documentation (text for people: READMEs, `docs/`, ADRs, plan.md, code comments; config, CI, deploy and test files count as code) -> write no `## Proof` section, and do not ask the reviewer for proof.
- Start with `**Try it yourself:**`: the easiest way for the owner to test the change, in 1-3 steps. Each step gives the command or the page to open. The last step says what the owner must see. Not possible before the merge -> say why.
- One entry per Done-when item that changes code: the item's text, the kind (`run`, `test` or `none`), then the command and its output in a code block.
- Copy the command and the output word for word. Never write, shorten or correct an output yourself.
- An entry has a `screenshot` -> write the PR body to `R/pr-body.md`, put `![<the item's text>](./proof-<n>.png)` in the entry, and add `--attach R/proof-<n>.png` to the `gh pr create` or `gh pr edit` command. `gh` uploads the image and corrects the link. The upload fails -> keep the text proof, and write "Screenshot not uploaded". Then delete the local images in both cases (`rm -f R/proof-*.png`): the PR description is the only place for them.
- Kind `none` -> write "Not proven: <why>". Never hide it.
- An output holds a secret or personal data -> replace that value with `<removed>` before you push.
- The clean review has no `proof`, or an item that changes code is missing -> ask the reviewer once for it (SendMessage). Still missing -> write "Not proven: the reviewer gave no proof".

## Comment mode (`/irs:shipit <PR#>`)
1. `gh pr checkout <PR#>`; `git pull`. Record the start time. Issue I = the `Closes #I` in the PR body. `gh issue view I --json body` -> `R/issue.md` (the original IMPLEMENTME).
2. Unresolved review threads (`gh api graphql`, pullRequest.reviewThreads where isResolved false: thread id, path, line, comment bodies) + the latest review's summary body -> `R/comments.json`.
3. `base = HEAD`. Implementer, mode `comments` (issue.md + comments file). Pass only these files. Never say how to solve a comment: issue.md can hold an owner decision about it.
4. Reviewer round 1 and 2 as in build steps 4-6, plus it checks every comment was addressed.
5. Clean -> push; reply on each thread with the implementer's reply + commit sha (`addPullRequestReviewThreadReply`). Never resolve threads; the user does.
   Then replace the `## Proof` section of the PR body with the new proof (`gh pr edit <PR#> --body-file R/pr-body.md`), or add it if there is none. The PR changes only documentation -> skip this step. Read the current body first, and change no other text in it.
6. Not clean -> no push, no replies.

## Report (build and comment mode)
Chat reply, terse bullets:
- The learn mode line.
- Built: what changed (files), tests added.
- Review 1: each finding (id, one line) and how it was fixed. Clean -> "clean".
- Review 2: clean, or each outstanding finding (id, one line). Not run -> say so.
- Open wording: each `wording` entry (id, one line), or leave the bullet out. In `R/report.md`: a Review findings row with type `wording` and fix `open`.
- Disputes and andons (question + options).
- Found outside this task: each implementer `notes` line, or leave the bullet out.
- Comment mode: per comment: changed | answered | disputed, one line.
- Gaps worth a test case: each review-1 finding's `miss_reason`, and in comment mode any comment the reviewer should have caught.
- Not clean: "Outstanding after review 2" list, then suggested skill edits (file, section, one-line change) drawn from the miss_reasons, then the next step:
  - Round 2 findings: "Next: nothing to run now. The daily report review reads this report. A wave builds the item again after the skills change. Optional: `/irs:retro T-<n>`." Never suggest a fix by hand and then `/irs:shipit`: the re-run starts from zero.
  - Andon: "Next: `/irs:implementme T-<n>` in <folder> to answer the question. Then `/clear` and `/irs:shipit` there."
- PR link and its checks line, or "no PR".
- Checks failed: "Next: open the failed check's link. Re-run it (`gh run rerun <run id> --failed`). It passes -> the test is flaky: merge, and fix the test in its own PR. It fails again -> name the failure in a PR review comment, then `/clear` and `/irs:shipit <PR#>`."
- Checks none: "No test checks this change: read the diff yourself before you merge." Then the clean line below.
- Clean, build mode: "Next: review PR #n on GitHub. Comments -> `/clear`, then `/irs:shipit <n>`. Merged -> `/clear`, then `/irs:shipit` for the next wave."

`R/report.md`: follow `report-template.md` in this skill's directory. Repo name (Facts, report file names): `gh repo view --json name -q .name`, never the folder name. A wave item runs in `<repo>-worktrees/T-<n>`. Keep its headings and their order; write "none" in an empty section.
- Cost: run `python3 <this skill's dir>/cost.py R/IMPLEMENTME.md R impl-1=<transcript> review-1=<transcript> ...` (comment mode: `R/issue.md`). Each transcript is the `output_file` of that subagent's task notification. No `output_file` -> give the agent id from the Agent result (`impl-1=<agentId>`); cost.py finds the transcript. Paste its output unchanged. Then judge each fluff candidate above 5% of its agent's cache read: keep (why the agent needed it) or cut (skill change).
- Change size: `git diff --numstat <base>...HEAD`, summed into src, tests and other.
- Finding type: bug, missing test, security, naming, docs, wording or out of scope.
- Put the cost tables only in `R/report.md`, not in chat or the PR body.
- Save the report: `~/Projects/shipit-reports/add-report.sh R/report.md <YYYY-MM-DD>-<repo>-T-<n>`, if that script exists. Never copy a report there by hand. It refuses a bad format once: correct the report, then run it again. A chunk report (wave mode): the same script, with the name `<YYYY-MM-DD>-<repo>-chunk-<N>`.
