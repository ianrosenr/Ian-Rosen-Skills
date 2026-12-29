# retro

Optional. The owner has a daily review job that reads each shipit report and opens a PR that improves the skills. Use this skill only when the owner wants to look at one miss now.

Skills repo: `~/Projects/Skills` (github.com/ianrosenr/Ian-Rosen-Skills). Not there -> ask for the path.

## Writing (ASD-STE100)
Write every output (chat, reports, files) in ASD-STE100 Simplified Technical English. Use at most 20 words in an instruction and 25 in a description. Write one instruction per sentence, in the active voice and simple tenses. Use simple, common words, and one word for one meaning. Use no idioms and no filler. Never change code, commands, paths, frontmatter, quoted user words, or a template's fixed headings and line formats.

## Read
Each model call reads the whole conversation again. Read each file one time. Print no file two times.
1. First call, in the app repo. The run dir R is `$(git rev-parse --git-common-dir)/shipit/T-<n>/` (default: the newest). A comment-mode run is in its `comments-<k>/` folder. Print:
   - `R/report.md`;
   - the list of files in R;
   - from each `impl-*.json` and `review-*.json`: only the keys `status`, `verdict`, `findings`, `resolved`, `disputes`, `andon`, `gaps`, `notes` and `owner_review` (use `jq`);
   - the `events` key of `R/state.json`.
2. Second call, only after you know which step has the gap:
   - `R/IMPLEMENTME.md`, when the gap can be in the plan of the item;
   - the commit of the fix (`git show <sha>`), only the files that the finding names;
   - the present text of the one skill file or script that owns the step, from `origin/main` of the Skills repo. The table below names it.
3. Read `CHANGELOG.md` of the Skills repo with `grep -n` for the rule. Its "Why" parts say why a rule exists. Never read the whole file.
4. Do not read a transcript (`session-*.json`), the whole diff of the item, or a skill file that the gap does not touch. The owner asks for more -> read it then.

| Step | Owner of the step |
|---|---|
| The item is too big or vague | `skills/grill/SKILL.md`, `skills/architecture/SKILL.md` |
| A decision is missing or its row in `docs/decisions.md` is not complete | `skills/architecture/SKILL.md` |
| IMPLEMENTME.md lacks a file, a decision or a test | `rules/modes/planner-wave.md`, `planner-hand.md`, their parts |
| The implementer did not follow its instructions | `rules/modes/implementer-*.md`, their parts |
| The reviewer missed it in round 1 | `rules/modes/reviewer-*.md`, their parts |
| The order of the agents, the number of rounds, the gaps loop, the proof check | `skills/shipit/rounds.py`, `agents.py` |
| What an agent loads at its start, its tools | `rules/contracts.json`, `skills/shipit/roles.py`, `sessions.py`, `hooks/agent_guard.py` |
| The merge decision | `skills/shipit/automerge.py`, `plan_pr.py` |
| The report | `skills/shipit/run_report.py`, `report-template.md` |
| A quick run (`.git/quick/<slug>/run-<n>/`) | `rules/modes/quick-*.md`, `skills/quick/quick.py` |

## Steps
1. Diagnose with the user, one gap at a time. For each outstanding finding, miss_reason and flagged comment, find the step that let it through. Blame the process, never the run. Propose a root cause; the user confirms or corrects.
2. Expected output: per confirmed gap, ask what the skill should have produced (e.g. "reviewer round 1 flags the missing name check at notes.py:12"). Write down the user's words.
3. First ask: can a tool catch this class of miss (a lint rule, a test, a hook, a check in a script)? Yes -> propose that instead of more skill text, because an agent can miss text. The check belongs in the app repo -> propose a new action item for its plan.md, and change no skill. Else a skill edit: the smallest change that stops this class of miss. Show the diff; apply only what the user approves.
4. A text in `rules/` -> change the file in `modes/` or `parts/`, never in `complete/`. Then run `python3 rules/join.py`. A part belongs to each mode that names it: check that the change is right for each one.
5. Test case per gap: `tests/cases/<skill>/<slug>/` in the Skills repo (format: Skills repo README, Tests). Build the fixture by hand from this run's files, trimmed to the minimum. No secrets, no recorded model output, no saved session. `expected.md` = the user's words from step 2. A changed script -> add a case to its test file in `tests/` and run only that file.
6. Bump the version of each edited skill file (minor: new rule; patch: wording). A text in `rules/` has its version in `rules/contracts.json`: bump each mode that uses it and add a CHANGELOG.md line.
7. Work in a new git worktree of the Skills repo, from `origin/main`. Branch `retro-t<n>-<slug>`, commit, push, `gh pr create` as ready, not draft (body: gaps, skill edits, new cases, `## Summary`, and the sections that `skills/shipit/pr_proof.py` writes: run it with no words to see how). Never merge.
Skill tests are paused. Do not run `tests/run.py`. Do not wait for CI.
The Skills repo is public. Put no text, name, host or URL from the app repo in the PR, the commits or the files. Name a report only by its ID.

## Done
Reply: PR link, gaps -> edits -> cases. Next, in a terminal in the app repo after the retro PR merges:
- IMPLEMENTME.md was the gap -> `irs implementme T-<n>` (it writes the file again; review it), then `shipit`.
- Otherwise -> `shipit`.
- The item has a folder `<repo>-worktrees/T-<n>` next to the repo -> run these commands in that folder.

## Output schema
The reply has these parts, in this order:
```
PR: <link>
Gaps:
- <gap> | step: <the step that let it through> | change: <file and one line, or "tool: <check>"> | case: <tests/cases/... or test file>
Not changed: <each gap with no change, and why>
Next: <the command for the owner>
```
