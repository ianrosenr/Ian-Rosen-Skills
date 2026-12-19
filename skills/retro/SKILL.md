---
name: retro
description: 'Optional: the daily report review handles most misses. After a /irs:shipit run that is not clean after its last review (or a PR comment that shows a skill gap), talk through what went wrong, then fix the skills in the Ian-Rosen-Skills repo, add test cases with the user''s expected outputs, bump versions, and open a PR there. Never runs the tests. args: "[T-n]"'
model: opus
disable-model-invocation: true
metadata:
  version: "1.5.1"
---

# retro

Optional. The owner has a daily review job that reads each shipit report and opens a PR that improves the skills. Use this skill only when the owner wants to look at one miss now.

Input: the run dir `$(git rev-parse --git-common-dir)/shipit/T-<n>/` in the app repo (default: newest), its `report.md` and JSON files, plus this chat. A comment-mode run is in its `comments-<k>/` folder.
Skills repo: `~/Projects/Skills` (github.com/ianrosenr/Ian-Rosen-Skills). Not there -> ask for the path.

## Writing (ASD-STE100)
Write every output in ASD-STE100 Simplified Technical English: chat, reports and every file you write. Use short sentences: 20 words max for an instruction, 25 for a description. Write one instruction per sentence, in the active voice and simple tenses. Use one word for one meaning and simple, common words. Do not use idioms or filler. Do not change code, paths, frontmatter, quoted user words, or a template's required headings and line formats.

## Steps
1. Diagnose with the user, one gap at a time. For each outstanding finding, miss_reason and flagged comment, find the step that let it through: plan (line item too big or vague), research, architecture (missing decision), implementme (missing file, decision or test), implementer (ignored its instructions), reviewer (missed it in round 1). Blame the process, never the run. Propose a root cause; the user confirms or corrects.
2. Expected output: per confirmed gap, ask what the skill should have produced (e.g. "reviewer round 1 flags the missing name check at notes.py:12"). Write down the user's words.
3. First ask: can a tool catch this class of miss (a lint rule, a test, a hook, a check in a script)? Yes -> propose that instead of more skill text, because an agent can miss text. The check belongs in the app repo -> propose a new action item for its plan.md, and change no skill. Else a skill edit: the smallest change that stops this class of miss. Show the diff; apply only what the user approves.
4. Test case per gap: `tests/cases/<skill>/<slug>/` in the Skills repo (format: Skills repo README, Tests). Build the fixture by hand from this run's files, trimmed to the minimum. No secrets, no recorded model output, no saved session. `expected.md` = the user's words from step 2.
5. Bump the version of each edited skill file (minor: new rule; patch: wording) and add a CHANGELOG.md line.
6. Branch `retro-t<n>-<slug>`, commit, push, `gh pr create` as ready, not draft (body: gaps, skill edits, new cases). Never merge.
Skill tests are paused. Do not run `tests/run.py`. Do not wait for CI.

## Done
Reply: PR link, gaps -> edits -> cases. Next, in the app repo after the retro PR merges: implementme was the gap -> `/irs:implementme T-<n>` (rewrites the file; review it), then `/irs:shipit`. Otherwise `/irs:shipit` (re-runs the same IMPLEMENTME.md from a clean branch). The item ran in a wave (its folder `<repo>-worktrees/T-<n>` exists next to the repo) -> run these commands in that folder.
