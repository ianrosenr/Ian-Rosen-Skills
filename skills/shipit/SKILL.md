---
name: shipit
description: "`/irs:shipit` approves and builds IMPLEMENTME.md: issue, implementer, reviewer, at most 2 review rounds, PR, report. `/irs:shipit <PR#>` addresses the user's review comments on that PR with the same loop. Never merges. `learn on|off` toggles learn mode. args: \"[PR#] [learn on|off]\""
disable-model-invocation: true
metadata:
  version: "1.9.0"
---

# shipit

You orchestrate. Implementer and reviewer are fresh subagents (Agent tool): `subagent_type: irs:implementer` (sonnet) and `irs:reviewer` (opus). They have only file and shell tools, so each starts with a much smaller prompt (see CHANGELOG). Type not found -> use general-purpose with `model: sonnet` or `model: opus`, and say so in the report. Prompt each: "Read `<this skill's dir>/implementer.md` (or `reviewer.md`) and follow it exactly. Inputs: <paths, mode, round>." Pass file paths, never pasted content. Tell each subagent: "`## Learn` in IMPLEMENTME.md is for the owner; ignore it." Add no other instructions: the subagent files hold the rules. Never merge. Never push to main.

Run dir: `R = $(git rev-parse --git-dir)/shipit/T-<n>` (inside .git, never committed). Save every subagent's JSON there word for word (`impl-1.json`, `review-1.json`, ...) plus `report.md`. Never shorten, rewrite or summarize it. /irs:retro reads it.

## Writing (ASD-STE100)
Write every output in ASD-STE100 Simplified Technical English: chat, reports and every file you write. Use short sentences: 20 words max for an instruction, 25 for a description. Write one instruction per sentence, in the active voice and simple tenses. Use one word for one meaning and simple, common words. Do not use idioms or filler. Do not change code, paths, frontmatter, quoted user words, or a template's required headings and line formats.

## Learn mode
Read `../implementme/learn.md` from this skill's directory. Handle the `learn on|off` arg as it says. Learn mode on -> the build-mode PR body gets a `## Learn` section (step 7).

## Fresh session (both modes, before any tool call)
`/irs:shipit` must start the conversation. Your context has an earlier user request, tool call, tool result, or a summary of them -> stop. Make no tool call. Reply: "Run `/clear`, then type `/irs:shipit` again. Each model call reads the whole conversation again, so a fresh session costs less." Session-start text (CLAUDE.md, memory, system notes) does not count.

## Few calls
Each model call reads the whole conversation again. Do each stage in one Bash call, never one call per command.
- Stages: build steps 1-3; step 7; the report data (`cost.py`, `git diff --numstat`, the report copies). Comment mode: steps 1-3; step 5.
- Chain the commands with `&&`, so a failed step stops the stage and prints its error. Print one short line per step (for example `gh issue create ... | tail -1`, `git rev-parse HEAD`).
- Write a file (a subagent's JSON, the PR body) with a quoted heredoc in the same call as the commands that use it.
- Send tool calls that do not depend on each other in one reply: save `impl-1.json` and start the reviewer together.

## Build mode (`/irs:shipit`)
1. Preconditions: on a `t-*` branch; repo-root IMPLEMENTME.md exists; its Questions section says none (else stop: answer them first); `gh auth status` ok. Record the start time (`date -u +%FT%TZ`) and copy IMPLEMENTME.md to R (cost.py reads it).
2. Issue:
   - `issue:` line is none -> `gh issue create --title "T-<n>: <title>" --body-file IMPLEMENTME.md`; write the number into the `issue:` line.
   - `issue: #I` already set (re-run after /irs:retro) -> copy IMPLEMENTME.md to R, `git reset --hard main`, restore the copy, `gh issue edit I --body-file IMPLEMENTME.md`.
3. Record `base = git rev-parse HEAD`. Implementer, mode `build`.
4. Reviewer, round 1 (base, IMPLEMENTME.md).
5. Findings -> record `fix_base = git rev-parse HEAD` -> implementer, mode `fix` (findings file) -> reviewer, round 2 (prior findings + implementer result + fix_base). Andon from either -> skip to 7.
6. Stop after round 2 whatever it says. Never a third round.
7. Clean (round 1 or 2 clean):
   - `git rm IMPLEMENTME.md` if it is tracked, else `rm IMPLEMENTME.md`; plan.md in this repo -> check `- [x] T-<n>`; it was the chunk's last unchecked item -> also set that chunk's `status: done`, and write `$(git rev-parse --git-dir)/shipit/chunk-<N>.md` from `chunk-report-template.md` in this skill's directory (data: each item's `R/report.md`, `gh pr list --state all --head plan-chunk-<N>`, plan.md). Commit `T-<n>: done`. plan.md in another repo -> do not edit it; the PR body and report say "plan.md is in <repo>. Check T-<n> there after the after-merge checks pass."
   - Push; `gh pr create --title "T-<n>: <title>"`, body: `Closes #I` (merging closes the issue; GitHub deletes the branch when the repo has auto-delete on), what changed, tests, the review summary (below). Learn mode on -> then `## Learn`: write it from `git diff <base>...HEAD`, with `file:line` in each note. Do not copy IMPLEMENTME's `## Learn`; describe the code as built.
8. Not clean (round 2 findings or an andon): no PR, no push. Branch and IMPLEMENTME.md stay.

## Comment mode (`/irs:shipit <PR#>`)
1. `gh pr checkout <PR#>`; `git pull`. Issue I = the `Closes #I` in the PR body. `gh issue view I --json body` -> `R/issue.md` (the original IMPLEMENTME).
2. Unresolved review threads (`gh api graphql`, pullRequest.reviewThreads where isResolved false: thread id, path, line, comment bodies) + the latest review's summary body -> `R/comments-<k>.json` (k = 1, 2, ... per comment-mode run).
3. `base = HEAD`. Implementer, mode `comments` (issue.md + comments file).
4. Reviewer round 1 and 2 as in build steps 4-6, plus it checks every comment was addressed.
5. Clean -> push; reply on each thread with the implementer's reply + commit sha (`addPullRequestReviewThreadReply`). Never resolve threads; the user does.
6. Not clean -> no push, no replies.

## Report (always)
Chat reply, terse bullets:
- The learn mode line.
- Built: what changed (files), tests added.
- Review 1: each finding (id, one line) and how it was fixed. Clean -> "clean".
- Review 2: clean, or each outstanding finding (id, one line). Not run -> say so.
- Disputes and andons (question + options).
- Comment mode: per comment: changed | answered | disputed, one line.
- Gaps worth a test case: each review-1 finding's `miss_reason`, and in comment mode any comment the reviewer should have caught.
- Not clean: "Outstanding after review 2" list, then suggested skill edits (file, section, one-line change) drawn from the miss_reasons, then "Next: `/irs:retro T-<n>`".
- PR link, or "no PR". A chunk report written -> its path.
- Clean, build mode: "Next: review PR #n on GitHub. Comments -> `/clear`, then `/irs:shipit <n>`. Merged -> `/clear`, then `/irs:implementme`."

`R/report.md`: follow `report-template.md` in this skill's directory. Keep its headings and their order; write "none" in an empty section.
- Cost: run `python3 <this skill's dir>/cost.py R/IMPLEMENTME.md R impl-1=<transcript> review-1=<transcript> ...` (comment mode: `R/issue.md`). Each transcript is the `output_file` of that subagent's task notification. Paste its output unchanged. Then judge each fluff candidate above 5% of its agent's cache read: keep (why the agent needed it) or cut (skill change).
- Change size: `git diff --numstat <base>...HEAD`, summed into src, tests and other.
- Finding type: bug, missing test, security, naming, docs or out of scope.
- Put the cost tables only in `R/report.md`, not in chat or the PR body.
